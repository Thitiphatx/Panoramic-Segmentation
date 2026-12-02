"""Claim jobs, segment supported cameras into MP4 + timestamps.json, and update Redis/DB."""

import json
import logging
import re
import shutil
import tempfile
import time
from pathlib import Path, PurePosixPath

import cv2
import numpy as np
from minio import Minio
from PIL import Image
from redis import Redis
from sqlalchemy.engine import Engine
from sqlmodel import Session

from workerv2.config import settings
from workerv2.models.sequence import Sequence
from workerv2.services.inferer import SegformerPredictor
from workerv2.utils.masks import class_color, class_coverage, colorize_mask
from workerv2.utils.oxts import load_oxts_frame, load_timestamps
from workerv2.utils.video import MP4VideoWriter

logger = logging.getLogger(__name__)
FINISHED_JOB_TTL_SECONDS = 300

CAMERAS: tuple[tuple[str, str, bool], ...] = (
    ("00", "data_rect", False),
    ("02", "data_rgb", True),
    ("03", "data_rgb", True),
)


def _finish_job(redis: Redis, job_id: str, status: str, **details: str | float | int) -> None:
    redis.hset(f"job:{job_id}", mapping={
        "status": status,
        "finished_at": time.time(),
        "lastupdated_at": time.time(),
        **details,
    })
    redis.expire(f"job:{job_id}", FINISHED_JOB_TTL_SECONDS)


def recover_interrupted_jobs(redis: Redis) -> None:
    """Requeue interrupted jobs so processing can resume from frame cache."""
    for key in redis.scan_iter(match="job:*"):
        status = redis.hget(key, "status")
        if status in {"Completed", "Failed", "Cancelled"}:
            if redis.ttl(key) < 0:
                redis.expire(key, FINISHED_JOB_TTL_SECONDS)
        elif status in {"Running", "Cancelling"}:
            if status == "Cancelling" or redis.hget(key, "cancel_requested") == "1":
                _finish_job(redis, key.removeprefix("job:"), "Cancelled")
            else:
                redis.hset(key, mapping={
                    "status": "Queued",
                    "lastupdated_at": time.time(),
                })
                redis.hdel(key, "started_at", "finished_at", "error")
        elif not status:
            _finish_job(
                redis,
                key.removeprefix("job:"),
                "Failed",
                error="Job record had no status when the worker restarted",
            )


def claim_job(redis: Redis, job_id: str) -> dict[str, str] | None:
    """Atomically claim a pending queue entry, ignoring duplicates."""
    claimed = redis.eval(
        "local status = redis.call('hget', KEYS[1], 'status') "
        "if status == 'Cancelling' or redis.call('hget', KEYS[1], 'cancel_requested') == '1' then "
        "redis.call('hset', KEYS[1], 'status', 'Cancelled', 'finished_at', ARGV[1]) "
        "redis.call('expire', KEYS[1], ARGV[2]) return 0 end "
        "if status ~= 'Queued' then return 0 end "
        "redis.call('hset', KEYS[1], 'status', 'Running', 'started_at', ARGV[1], 'lastupdated_at', ARGV[1]) "
        "return 1",
        1,
        f"job:{job_id}",
        str(time.time()),
        FINISHED_JOB_TTL_SECONDS,
    )
    return redis.hgetall(f"job:{job_id}") if claimed else None


def _predictor_for(
    model_id: str,
    predictors: dict[str, SegformerPredictor],
) -> SegformerPredictor:
    match = re.fullmatch(r"(?:segformer-)?b([0-5])(?:-cityscapes)?", model_id)
    if not match:
        raise ValueError(f"Unsupported model_id: {model_id}")
    variant = f"b{match.group(1)}"
    if variant not in predictors:
        model_dir = settings.model_dir / variant
        if not model_dir.is_dir():
            raise FileNotFoundError(f"Model {model_id} is unavailable at {model_dir}")
        predictors[variant] = SegformerPredictor(model_dir)
    return predictors[variant]


def _cancel_requested(redis: Redis, job_id: str) -> bool:
    return redis.hget(f"job:{job_id}", "cancel_requested") == "1"


def _list_camera_frames(storage: Minio, sequence_id: str, camera_id: str, folder: str) -> list[tuple[str, str]]:
    """Return sorted (frame_id, object_name) pairs for one camera."""
    prefix = f"raw/{sequence_id}/image_{camera_id}/{folder}/"
    objects = storage.list_objects(settings.s3_bucket, prefix=prefix, recursive=False)
    frames = [
        (PurePosixPath(obj.object_name).stem, obj.object_name)
        for obj in objects
        if not obj.is_dir and obj.object_name.lower().endswith(".png")
    ]
    frames.sort(key=lambda item: item[0])
    return frames


def _download_video(storage: Minio, object_name: str, output_path: Path) -> None:
    response = storage.get_object(settings.s3_bucket, object_name)
    try:
        with output_path.open("wb") as output_file:
            shutil.copyfileobj(response, output_file, length=1024 * 1024)
    finally:
        response.close()
        response.release_conn()


def _frame_cache_paths(job_cache_dir: Path, camera_id: str, frame_id: str) -> tuple[Path, Path]:
    # Frame IDs come from storage metadata; normalize them to keep cache paths local.
    safe_frame_id = re.sub(r"[^A-Za-z0-9_.-]", "_", frame_id)
    camera_dir = job_cache_dir / f"image_{camera_id}"
    return camera_dir / f"{safe_frame_id}.png", camera_dir / f"{safe_frame_id}.json"


def _load_cached_frame(mask_path: Path, metadata_path: Path, frame_id: str, frame_index: int):
    try:
        with Image.open(mask_path) as cached_mask:
            mask = np.asarray(cached_mask.convert("L"), dtype=np.uint8)
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if not isinstance(metadata, dict):
            return None
        if metadata.get("frame_id") != frame_id or metadata.get("frame_index") != frame_index:
            return None
        return mask, metadata
    except (OSError, ValueError, json.JSONDecodeError):
        return None


def _save_cached_frame(
    mask_path: Path,
    metadata_path: Path,
    mask: np.ndarray,
    metadata: dict[str, object],
) -> None:
    mask_path.parent.mkdir(parents=True, exist_ok=True)
    # Replace atomically so a process killed during a write never leaves a valid-looking partial result.
    with tempfile.NamedTemporaryFile(dir=mask_path.parent, suffix=".png", delete=False) as temp_mask:
        temp_mask_path = Path(temp_mask.name)
    with tempfile.NamedTemporaryFile(dir=metadata_path.parent, suffix=".json", mode="w", encoding="utf-8", delete=False) as temp_metadata:
        temp_metadata_path = Path(temp_metadata.name)
    try:
        Image.fromarray(mask.astype(np.uint8), mode="L").save(temp_mask_path, format="PNG")
        temp_metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
        temp_mask_path.replace(mask_path)
        temp_metadata_path.replace(metadata_path)
    finally:
        temp_mask_path.unlink(missing_ok=True)
        temp_metadata_path.unlink(missing_ok=True)


def _set_sequence_status(engine: Engine, sequence_id: str, status: str) -> None:
    with Session(engine) as session:
        sequence = session.get(Sequence, sequence_id)
        if sequence is not None:
            sequence.status = status
            session.add(sequence)
            session.commit()


def process_job(
    job_id: str,
    job: dict[str, str],
    redis: Redis,
    engine: Engine,
    storage: Minio,
    predictors: dict[str, SegformerPredictor],
) -> None:
    model_id = job.get("model_id", "")
    sequence_id = job.get("sequence_id", "")
    fps = settings.video_fps

    try:
        with Session(engine) as session:
            sequence = session.get(Sequence, sequence_id)
            if sequence is None:
                raise ValueError(f"Sequence {sequence_id} was not found")

            sequence.status = "Processing"
            session.add(sequence)
            session.commit()

        predictor = _predictor_for(model_id, predictors)

        with Session(engine) as session:
            sequence = session.get(Sequence, sequence_id)
            sequence_info = dict(sequence.info) if sequence and isinstance(sequence.info, dict) else {}
        cameras_info = sequence_info.get("cameras", {}) if isinstance(sequence_info.get("cameras"), dict) else {}
        camera_frames: dict[str, list[str]] = {}
        for camera_id, folder, _ in CAMERAS:
            camera_info = cameras_info.get(camera_id, {}) if isinstance(cameras_info.get(camera_id), dict) else {}
            frame_ids = camera_info.get("frame_ids")
            if not isinstance(frame_ids, list) or not all(isinstance(frame_id, str) for frame_id in frame_ids):
                frame_ids = [frame_id for frame_id, _ in _list_camera_frames(storage, sequence_id, camera_id, folder)]
            if not frame_ids:
                raise ValueError(f"No raw frames found for {sequence_id}/image_{camera_id}/{folder}")
            camera_frames[camera_id] = frame_ids

        total = sum(len(frames) for frames in camera_frames.values())
        completed = 0
        redis.hset(f"job:{job_id}", mapping={"total": total, "completed": 0, "progress": 0, "lastupdated_at": time.time()})

        camera_results: dict[str, dict[str, str | int]] = {}
        safe_sequence = re.sub(r"[^A-Za-z0-9_.-]", "_", sequence_id)
        safe_model = re.sub(r"[^A-Za-z0-9_.-]", "_", model_id)
        job_cache_dir = settings.cache_dir / safe_sequence / safe_model

        for camera_id, _, _ in CAMERAS:
            timestamps = load_timestamps(storage, settings.s3_bucket, sequence_id, camera_id)
            frames = camera_frames[camera_id]
            cached_frames: list[tuple[Path, Path]] = [
                _frame_cache_paths(job_cache_dir, camera_id, frame_id) for frame_id in frames
            ]

            with tempfile.TemporaryDirectory() as tmp_dir:
                raw_video_path = Path(tmp_dir) / "raw.mp4"
                camera_info = cameras_info.get(camera_id, {}) if isinstance(cameras_info.get(camera_id), dict) else {}
                raw_video_key = camera_info.get("raw_video") or f"result/{sequence_id}/image_{camera_id}/raw.mp4"
                needs_inference = any(
                    _load_cached_frame(*paths, frame_id, index) is None
                    for index, (frame_id, paths) in enumerate(zip(frames, cached_frames))
                )
                capture: cv2.VideoCapture | None = None
                if needs_inference:
                    _download_video(storage, raw_video_key, raw_video_path)
                    capture = cv2.VideoCapture(str(raw_video_path))
                    if not capture.isOpened():
                        raise ValueError(f"Could not open raw video {raw_video_key}")

                try:
                    for frame_index, (frame_id, cache_paths) in enumerate(zip(frames, cached_frames)):
                        if _cancel_requested(redis, job_id):
                            _set_sequence_status(engine, sequence_id, "Not Segmented")
                            _finish_job(redis, job_id, "Cancelled")
                            return

                        cached = _load_cached_frame(*cache_paths, frame_id, frame_index)
                        if cached is None:
                            assert capture is not None
                            capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
                            ok, bgr = capture.read()
                            if not ok:
                                raise ValueError(f"Raw video {raw_video_key} ended at frame {frame_index}")
                            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                            image = Image.fromarray(rgb)
                            mask, elapsed_ms, labels = predictor.predict(image)
                            coverage = class_coverage(mask, labels)
                            metadata = {
                                "frame_id": frame_id,
                                "frame_index": frame_index,
                                "inference_time_ms": round(elapsed_ms, 3),
                                "most_found_class": (
                                    max(coverage, key=lambda item: item["pixel_count"])["class_name"]
                                    if coverage else ""
                                ),
                                "classes": {item["class_name"]: item["percentage"] for item in coverage},
                                "class_colors": {
                                    item["class_name"]: "#{:02x}{:02x}{:02x}".format(*class_color(item["class_id"]))
                                    for item in coverage
                                },
                            }
                            _save_cached_frame(*cache_paths, mask, metadata)
                            del image, rgb, mask, bgr
                        else:
                            elapsed_ms = cached[1].get("inference_time_ms", 0)

                        completed += 1
                        redis.hset(f"job:{job_id}", mapping={
                            "lastupdated_at": time.time(),
                            "completed": completed,
                            "progress": round(completed * 100 / total),
                            "current_camera": camera_id,
                            "current_frame": frame_id,
                            "inference_time_ms": elapsed_ms,
                        })
                finally:
                    if capture is not None:
                        capture.release()

                # Render from disk in a second pass; only one cached mask is resident at a time.
                video_path = Path(tmp_dir) / "result.mp4"
                timestamps_path = Path(tmp_dir) / "timestamps.json"
                writer: MP4VideoWriter | None = None
                try:
                    with timestamps_path.open("w", encoding="utf-8") as timestamp_file:
                        timestamp_file.write("[")
                        for frame_index, (frame_id, cache_paths) in enumerate(zip(frames, cached_frames)):
                            if _cancel_requested(redis, job_id):
                                _set_sequence_status(engine, sequence_id, "Not Segmented")
                                _finish_job(redis, job_id, "Cancelled")
                                return
                            cached = _load_cached_frame(*cache_paths, frame_id, frame_index)
                            if cached is None:
                                raise RuntimeError(f"Cached result missing for frame {frame_id}")
                            mask, metadata = cached
                            if writer is None:
                                writer = MP4VideoWriter(video_path, mask.shape[1], mask.shape[0], fps)
                            writer.write_rgb(np.asarray(colorize_mask(mask), dtype=np.uint8))

                            gps = load_oxts_frame(storage, settings.s3_bucket, sequence_id, frame_id)
                            if frame_index:
                                timestamp_file.write(",")
                            json.dump({
                                "frame_id": frame_id,
                                "frame_index": frame_index,
                                "timestamp": round(frame_index / fps, 6),
                                "date": timestamps[frame_index] if frame_index < len(timestamps) else "",
                                "gps": gps,
                                "most_found_class": metadata.get("most_found_class", ""),
                                "classes": metadata.get("classes", {}),
                                "class_colors": metadata.get("class_colors", {}),
                            }, timestamp_file)
                            del mask
                        timestamp_file.write("]")
                finally:
                    if writer is not None:
                        writer.close()

                result_video_key = f"result/{sequence_id}/image_{camera_id}/result.mp4"
                storage.fput_object(
                    settings.s3_bucket,
                    result_video_key,
                    str(video_path),
                    content_type="video/mp4",
                )
                timestamps_key = f"result/{sequence_id}/image_{camera_id}/timestamps.json"
                storage.fput_object(
                    settings.s3_bucket,
                    timestamps_key,
                    str(timestamps_path),
                    content_type="application/json",
                )

            camera_results[camera_id] = {
                "result_video": result_video_key,
                "timestamps": timestamps_key,
                "frame_count": len(frames),
            }

        if _cancel_requested(redis, job_id):
            _set_sequence_status(engine, sequence_id, "Not Segmented")
            _finish_job(redis, job_id, "Cancelled")
            return

        with Session(engine) as session:
            sequence = session.get(Sequence, sequence_id)
            if sequence is not None:
                existing_info = dict(sequence.info) if isinstance(sequence.info, dict) else {}
                existing_cameras = existing_info.get("cameras", {})
                if not isinstance(existing_cameras, dict):
                    existing_cameras = {}
                cameras_info = {
                    camera_id: {
                        **(existing_cameras.get(camera_id, {}) if isinstance(existing_cameras.get(camera_id), dict) else {}),
                        **camera_result,
                    }
                    for camera_id, camera_result in camera_results.items()
                }
                sequence.status = "Segmented"
                sequence.info = {
                    **existing_info,
                    "model_id": model_id,
                    "fps": fps,
                    "cameras": cameras_info,
                }
                session.add(sequence)
                session.commit()

        _finish_job(redis, job_id, "Completed")
        shutil.rmtree(job_cache_dir, ignore_errors=True)
    except Exception as error:
        logger.exception("Job %s failed", job_id)
        try:
            _set_sequence_status(engine, sequence_id, "Not Segmented")
        except Exception:
            logger.exception("Could not reset sequence %s after job failure", sequence_id)
        _finish_job(redis, job_id, "Failed", error=str(error))
