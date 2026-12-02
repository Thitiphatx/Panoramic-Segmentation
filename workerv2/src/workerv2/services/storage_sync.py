"""Discover KITTI-360 sequences, undistort fisheye cameras, and encode raw videos."""

import hashlib
import logging
import tempfile
import time
from pathlib import Path, PurePosixPath

import cv2
import numpy as np
from minio import Minio
from minio.error import S3Error
from PIL import Image
from redis import Redis
from sqlalchemy.engine import Engine
from sqlmodel import Session, select

from workerv2.config import settings
from workerv2.models.sequence import Sequence
from workerv2.utils.undistort import Undistorter
from workerv2.utils.video import MP4VideoWriter

logger = logging.getLogger(__name__)
CAMERAS = (("00", "data_rect", False), ("02", "data_rgb", True), ("03", "data_rgb", True))
FINISHED_TTL = 300


def _update(redis: Redis, sync_id: str, values: dict[str, str | int | float]) -> None:
    key = f"job:{sync_id}"
    redis.hset(key, mapping={**values, "lastupdated_at": time.time()})
    status = values.get("status") or redis.hget(key, "status")
    redis.expire(key, FINISHED_TTL if status in {"Completed", "Failed", "Cancelled"} else 604800)


def _finish(redis: Redis, sync_id: str, status: str, message: str) -> None:
    final_status = {
        "completed": "Completed",
        "failed": "Failed",
        "cancelled": "Cancelled",
    }[status]
    values: dict[str, str | int | float] = {
        "status": final_status, "stage": status, "message": message, "finished_at": time.time(),
    }
    if status == "completed":
        values["progress"] = 100
    _update(redis, sync_id, values)


def _cancelled(redis: Redis, sync_id: str) -> bool:
    return redis.hget(f"job:{sync_id}", "cancel_requested") == "1"


def _objects(storage: Minio, sequence_id: str, camera_id: str, folder: str) -> list[tuple[str, str, str]]:
    prefix = f"raw/{sequence_id}/image_{camera_id}/{folder}/"
    frames = [
        (
            PurePosixPath(item.object_name).stem,
            item.object_name,
            f"{item.etag or ''}:{item.size}",
        )
        for item in storage.list_objects(settings.s3_bucket, prefix=prefix, recursive=False)
        if not item.is_dir and item.object_name.lower().endswith(".png")
    ]
    return sorted(frames, key=lambda item: item[0])


def _fingerprint(values: list[str]) -> str:
    return hashlib.sha256("\n".join(values).encode("utf-8")).hexdigest()


def _oxts_fingerprint(storage: Minio, sequence_id: str) -> str:
    prefix = f"raw/{sequence_id}/oxts/data/"
    fingerprints = sorted(
        f"{PurePosixPath(item.object_name).name}:{item.etag or ''}:{item.size}"
        for item in storage.list_objects(settings.s3_bucket, prefix=prefix, recursive=False)
        if not item.is_dir and item.object_name.lower().endswith(".txt")
    )
    return _fingerprint(fingerprints)


def _timestamps(storage: Minio, sequence_id: str) -> list[str]:
    for key in (f"raw/{sequence_id}/image_00/timestamps.txt", f"raw/{sequence_id}/oxts/timestamps.txt"):
        try:
            response = storage.get_object(settings.s3_bucket, key)
        except S3Error as exc:
            if exc.code in {"NoSuchKey", "NoSuchBucket"}:
                continue
            raise
        try:
            return [line.strip() for line in response.read().decode("utf-8-sig").splitlines() if line.strip()]
        finally:
            response.close()
            response.release_conn()
    return []


def _load_rgb(storage: Minio, object_name: str, undistorter: Undistorter | None) -> Image.Image:
    response = storage.get_object(settings.s3_bucket, object_name)
    try:
        content = response.read()
    finally:
        response.close()
        response.release_conn()
    if undistorter is None:
        from io import BytesIO
        return Image.open(BytesIO(content)).convert("RGB")
    bgr = cv2.imdecode(np.frombuffer(content, dtype=np.uint8), cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError(f"Could not decode image object {object_name}")
    return Image.fromarray(cv2.cvtColor(undistorter.undistort(bgr), cv2.COLOR_BGR2RGB))


def _check_cancel(redis: Redis, sync_id: str) -> None:
    if _cancelled(redis, sync_id):
        raise InterruptedError("Storage sync cancelled")


def process_storage_sync(sync_id: str, redis: Redis, engine: Engine, storage: Minio) -> None:
    _update(redis, sync_id, {
        "stage": "discovering",
        "message": "Starting storage sync",
    })

    try:
        sequence_ids = sorted(
            item.object_name.removeprefix("raw/").strip("/")
            for item in storage.list_objects(settings.s3_bucket, prefix="raw/", recursive=False)
            if item.is_dir
        )
        discovered: dict[str, dict[str, list[tuple[str, str, str]]]] = {}
        timestamp_map: dict[str, list[str]] = {}
        oxts_fingerprint_map: dict[str, str] = {}
        for sequence_id in sequence_ids:
            _check_cancel(redis, sync_id)
            discovered[sequence_id] = {
                camera: _objects(storage, sequence_id, camera, folder)
                for camera, folder, _ in CAMERAS
            }
            timestamp_map[sequence_id] = _timestamps(storage, sequence_id)
            oxts_fingerprint_map[sequence_id] = _oxts_fingerprint(storage, sequence_id)
            _update(redis, sync_id, {"stage": "discovering", "current_sequence": sequence_id, "message": "Listing sequence contents"})

        total = sum(len(frames) for cameras in discovered.values() for frames in cameras.values())
        _update(redis, sync_id, {"stage": "videos", "completed": 0, "total": total, "progress": 0, "message": "Encoding undistorted camera videos"})
        completed = 0
        with Session(engine) as session:
            existing = {seq.id: seq for seq in session.exec(select(Sequence)).all()}
            for sequence_id in sequence_ids:
                _check_cancel(redis, sync_id)
                sequence = existing.get(sequence_id)
                info = dict(sequence.info) if sequence and isinstance(sequence.info, dict) else {}
                previous = info.get("cameras", {}) if isinstance(info.get("cameras"), dict) else {}
                cameras_info: dict[str, dict[str, object]] = {}
                sequence_inputs_changed = False
                timestamp_fingerprint = hashlib.sha256(
                    "\n".join(timestamp_map[sequence_id]).encode("utf-8")
                ).hexdigest()
                if info.get("timestamp_fingerprint") != timestamp_fingerprint:
                    sequence_inputs_changed = True
                oxts_fingerprint = oxts_fingerprint_map[sequence_id]
                if info.get("oxts_fingerprint") != oxts_fingerprint:
                    sequence_inputs_changed = True
                primary_frames = discovered[sequence_id].get("00", [])
                for camera_id, _, needs_undistort in CAMERAS:
                    frames = discovered[sequence_id][camera_id]
                    frame_ids = [frame_id for frame_id, _, _ in frames]
                    source_fingerprint = _fingerprint([fingerprint for _, _, fingerprint in frames])
                    video_key = f"result/{sequence_id}/image_{camera_id}/raw.mp4"
                    previous_camera = previous.get(camera_id, {}) if isinstance(previous.get(camera_id), dict) else {}
                    try:
                        storage.stat_object(settings.s3_bucket, video_key)
                        video_exists = True
                    except S3Error as exc:
                        if exc.code not in {"NoSuchKey", "NoSuchBucket", "NotFound"}:
                            raise
                        video_exists = False
                    source_changed = (
                        previous_camera.get("frame_ids") != frame_ids
                        or previous_camera.get("source_fingerprint") != source_fingerprint
                        or (bool(frames) and not video_exists)
                        or (bool(frames) and needs_undistort and previous_camera.get("undistorted") is not True)
                    )
                    sequence_inputs_changed = sequence_inputs_changed or source_changed
                    needs_rebuild = bool(frames) and source_changed
                    if not frames and video_exists:
                        storage.remove_object(settings.s3_bucket, video_key)
                    if needs_rebuild:
                        undistorter = None
                        if needs_undistort:
                            calibration = settings.calibration_dir / f"image_{camera_id}.yaml"
                            if not calibration.is_file():
                                raise FileNotFoundError(f"Calibration file missing: {calibration}")
                            undistorter = Undistorter(calibration)
                        with tempfile.TemporaryDirectory() as tmp:
                            output = Path(tmp) / "raw.mp4"
                            writer: MP4VideoWriter | None = None
                            try:
                                for frame_id, object_name, _ in frames:
                                    _check_cancel(redis, sync_id)
                                    image = _load_rgb(storage, object_name, undistorter)
                                    if writer is None:
                                        writer = MP4VideoWriter(output, image.width, image.height, settings.video_fps)
                                    writer.write_rgb(np.asarray(image, dtype=np.uint8))
                                    completed += 1
                                    _update(redis, sync_id, {
                                        "completed": completed, "total": total,
                                        "progress": round(completed * 95 / total) if total else 95,
                                        "current_sequence": sequence_id, "current_camera": camera_id,
                                        "current_frame": frame_id, "message": f"Encoding camera {camera_id} raw.mp4",
                                    })
                            finally:
                                if writer is not None:
                                    writer.close()
                            storage.fput_object(settings.s3_bucket, video_key, str(output), content_type="video/mp4")
                    else:
                        completed += len(frames)
                        _update(redis, sync_id, {
                            "completed": completed, "total": total,
                            "progress": round(completed * 95 / total) if total else 95,
                            "current_sequence": sequence_id, "current_camera": camera_id,
                            "message": f"Camera {camera_id} raw.mp4 up to date",
                        })
                    camera_info: dict[str, object] = {
                        **previous_camera, "raw_video": video_key if frames else "",
                        "frame_count": len(frames), "frame_ids": frame_ids,
                        "source_fingerprint": source_fingerprint,
                        "undistorted": needs_undistort,
                    }
                    if source_changed:
                        camera_info.pop("result_video", None)
                        camera_info.pop("timestamps", None)
                    cameras_info[camera_id] = camera_info

                primary_ids = [frame_id for frame_id, _, _ in primary_frames]
                frame_count = len(primary_ids)
                if sequence_inputs_changed:
                    info.pop("model_id", None)
                    for camera_info in cameras_info.values():
                        camera_info.pop("result_video", None)
                        camera_info.pop("timestamps", None)
                sequence_info = {
                    **info, "frame": frame_count,
                    "duration": frame_count / settings.video_fps if settings.video_fps else 0,
                    "fps": settings.video_fps,
                    "date": timestamp_map[sequence_id][0] if timestamp_map[sequence_id] else "",
                    "timestamp_fingerprint": timestamp_fingerprint,
                    "oxts_fingerprint": oxts_fingerprint,
                    "cameras": cameras_info,
                }
                if sequence is None:
                    sequence = Sequence(id=sequence_id, status="Not Segmented", preview=f"raw/{sequence_id}/image_00/data_rect/{primary_ids[0]}.png" if primary_ids else "", info=sequence_info)
                else:
                    sequence.preview = f"raw/{sequence_id}/image_00/data_rect/{primary_ids[0]}.png" if primary_ids else ""
                    sequence.info = sequence_info
                    if sequence_inputs_changed:
                        sequence.status = "Not Segmented"
                    else:
                        sequence.status = sequence.status or "Not Segmented"
                session.add(sequence)
            _update(redis, sync_id, {"stage": "saving", "completed": total, "total": total, "progress": 98, "message": "Saving sequence metadata"})
            _check_cancel(redis, sync_id)
            session.commit()
        _finish(redis, sync_id, "completed", "Storage sync completed")
    except InterruptedError:
        _finish(redis, sync_id, "cancelled", "Storage sync cancelled")
    except Exception as exc:
        _update(redis, sync_id, {"error": str(exc)[:500]})
        _finish(redis, sync_id, "failed", "Storage sync failed")
        logger.exception("Storage sync %s failed", sync_id)
