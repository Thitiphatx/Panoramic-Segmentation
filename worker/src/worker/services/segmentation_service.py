"""Segment synced camera videos into result.mp4 + timestamps.json and update DB."""

import json
import logging
import shutil
import tempfile
from pathlib import Path, PurePosixPath

import cv2
import numpy as np
from minio import Minio
from PIL import Image
from sqlalchemy.engine import Engine
from sqlmodel import Session

from worker.config import settings
from worker.models.sequence import Sequence
from worker.services.inferer import ModelRegistry, SegformerPredictor
from worker.services.job_queue import JobCancelledError, JobTracker
from worker.utils.cache import FrameCache
from worker.utils.masks import class_color, class_coverage, colorize_mask
from worker.utils.oxts import load_oxts_frame, load_timestamps
from worker.utils.paths import (
    CAMERAS,
    raw_frames_prefix,
    raw_video_key,
    result_video_key,
    timestamps_json_key,
)
from worker.utils.video import MP4VideoWriter

logger = logging.getLogger(__name__)


class SegmentationService:
    """Runs SegFormer inference across all cameras for a sequence and uploads video outputs."""

    def __init__(self, engine: Engine, storage: Minio, models: ModelRegistry) -> None:
        self._engine = engine
        self._storage = storage
        self._models = models
        self._bucket = settings.s3_bucket

    def run(self, tracker: JobTracker, sequence_id: str, model_id: str) -> None:
        fps = settings.video_fps
        cache = FrameCache(settings.cache_dir, sequence_id, model_id)
        try:
            sequence_info = self._mark_sequence_processing(sequence_id)
            predictor = self._models.get(model_id)

            cameras_info = sequence_info.get("cameras", {})
            if not isinstance(cameras_info, dict):
                cameras_info = {}

            camera_frames = self._resolve_camera_frames(sequence_id, cameras_info)
            total = sum(len(frames) for frames in camera_frames.values())
            completed = 0
            tracker.update(total=total, completed=0)

            camera_results: dict[str, dict[str, str | int]] = {}
            for cam in CAMERAS:
                frames = camera_frames[cam.camera_id]
                camera_info = cameras_info.get(cam.camera_id, {})
                if not isinstance(camera_info, dict):
                    camera_info = {}
                raw_key = camera_info.get("raw_video") or raw_video_key(sequence_id, cam.camera_id)

                completed, result_entry = self._process_camera(
                    tracker=tracker,
                    cache=cache,
                    predictor=predictor,
                    sequence_id=sequence_id,
                    camera_id=cam.camera_id,
                    raw_key=str(raw_key),
                    frames=frames,
                    fps=fps,
                    completed=completed,
                    total=total,
                )
                camera_results[cam.camera_id] = result_entry

            tracker.check_cancelled()
            self._save_sequence_results(sequence_id, model_id, fps, camera_results)
            tracker.complete()
            cache.clear()
        except JobCancelledError:
            self._set_sequence_status(sequence_id, "Not Segmented")
            tracker.cancel()
        except Exception as exc:
            logger.exception("Segmentation job %s failed", tracker.job_id)
            try:
                self._set_sequence_status(sequence_id, "Not Segmented")
            except Exception:
                logger.exception("Could not reset sequence %s after job failure", sequence_id)
            tracker.fail(str(exc))

    def _mark_sequence_processing(self, sequence_id: str) -> dict[str, object]:
        with Session(self._engine) as session:
            sequence = session.get(Sequence, sequence_id)
            if sequence is None:
                raise ValueError(f"Sequence {sequence_id} was not found")
            sequence_info = dict(sequence.info) if isinstance(sequence.info, dict) else {}
            sequence.status = "Processing"
            session.add(sequence)
            session.commit()
            return sequence_info

    def _set_sequence_status(self, sequence_id: str, status: str) -> None:
        with Session(self._engine) as session:
            sequence = session.get(Sequence, sequence_id)
            if sequence is not None:
                sequence.status = status
                session.add(sequence)
                session.commit()

    def _resolve_camera_frames(
        self,
        sequence_id: str,
        cameras_info: dict[str, object],
    ) -> dict[str, list[str]]:
        camera_frames: dict[str, list[str]] = {}
        for cam in CAMERAS:
            camera_info = cameras_info.get(cam.camera_id, {})
            frame_ids = camera_info.get("frame_ids") if isinstance(camera_info, dict) else None
            if not isinstance(frame_ids, list) or not all(isinstance(fid, str) for fid in frame_ids):
                prefix = raw_frames_prefix(sequence_id, cam.camera_id, cam.raw_folder)
                objects = self._storage.list_objects(self._bucket, prefix=prefix, recursive=False)
                frame_ids = sorted(
                    PurePosixPath(obj.object_name).stem
                    for obj in objects
                    if not obj.is_dir and obj.object_name.lower().endswith(".png")
                )
            if not frame_ids:
                raise ValueError(
                    f"No raw frames found for {sequence_id}/image_{cam.camera_id}/{cam.raw_folder}"
                )
            camera_frames[cam.camera_id] = frame_ids
        return camera_frames

    def _download_video(self, object_name: str, output_path: Path) -> None:
        response = self._storage.get_object(self._bucket, object_name)
        try:
            with output_path.open("wb") as output_file:
                shutil.copyfileobj(response, output_file, length=1024 * 1024)
        finally:
            response.close()
            response.release_conn()

    def _infer_missing_frames(
        self,
        *,
        tracker: JobTracker,
        cache: FrameCache,
        predictor: SegformerPredictor,
        camera_id: str,
        raw_key: str,
        raw_video_path: Path,
        frames: list[str],
        completed: int,
        total: int,
    ) -> int:
        needs_inference = any(
            cache.load(camera_id, frame_id, index) is None
            for index, frame_id in enumerate(frames)
        )
        capture: cv2.VideoCapture | None = None
        if needs_inference:
            self._download_video(raw_key, raw_video_path)
            capture = cv2.VideoCapture(str(raw_video_path))
            if not capture.isOpened():
                raise ValueError(f"Could not open raw video {raw_key}")

        try:
            for frame_index, frame_id in enumerate(frames):
                tracker.check_cancelled()
                if cache.load(camera_id, frame_id, frame_index) is None:
                    assert capture is not None
                    capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
                    ok, bgr = capture.read()
                    if not ok:
                        raise ValueError(f"Raw video {raw_key} ended at frame {frame_index}")
                    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                    image = Image.fromarray(rgb)
                    mask, _, labels = predictor.predict(image)
                    coverage = class_coverage(mask, labels)
                    metadata: dict[str, object] = {
                        "frame_id": frame_id,
                        "frame_index": frame_index,
                        "most_found_class": (
                            max(coverage, key=lambda item: item["pixel_count"])["class_name"]
                            if coverage
                            else ""
                        ),
                        "classes": {item["class_name"]: item["percentage"] for item in coverage},
                        "class_colors": {
                            item["class_name"]: "#{:02x}{:02x}{:02x}".format(*class_color(item["class_id"]))
                            for item in coverage
                        },
                    }
                    cache.save(camera_id, frame_id, mask, metadata)
                    del image, rgb, mask, bgr

                completed += 1
                tracker.update(
                    completed=completed,
                    total=total,
                    current_camera=camera_id,
                    current_frame=frame_id,
                )
        finally:
            if capture is not None:
                capture.release()
        return completed

    def _render_camera_outputs(
        self,
        *,
        tracker: JobTracker,
        cache: FrameCache,
        sequence_id: str,
        camera_id: str,
        frames: list[str],
        timestamps: list[str],
        fps: float,
        video_path: Path,
        timestamps_path: Path,
    ) -> None:
        # Render from disk in a second pass so only one cached mask stays in memory at a time.
        writer: MP4VideoWriter | None = None
        try:
            with timestamps_path.open("w", encoding="utf-8") as timestamp_file:
                timestamp_file.write("[")
                for frame_index, frame_id in enumerate(frames):
                    tracker.check_cancelled()
                    cached = cache.load(camera_id, frame_id, frame_index)
                    if cached is None:
                        raise RuntimeError(f"Cached result missing for frame {frame_id}")
                    mask, metadata = cached
                    if writer is None:
                        writer = MP4VideoWriter(video_path, mask.shape[1], mask.shape[0], fps)
                    writer.write_rgb(np.asarray(colorize_mask(mask), dtype=np.uint8))

                    gps = load_oxts_frame(self._storage, self._bucket, sequence_id, frame_id)
                    if frame_index:
                        timestamp_file.write(",")
                    json.dump(
                        {
                            "frame_id": frame_id,
                            "frame_index": frame_index,
                            "timestamp": round(frame_index / fps, 6),
                            "date": timestamps[frame_index] if frame_index < len(timestamps) else "",
                            "gps": gps,
                            "most_found_class": metadata.get("most_found_class", ""),
                            "classes": metadata.get("classes", {}),
                            "class_colors": metadata.get("class_colors", {}),
                        },
                        timestamp_file,
                    )
                    del mask
                timestamp_file.write("]")
        finally:
            if writer is not None:
                writer.close()

    def _process_camera(
        self,
        *,
        tracker: JobTracker,
        cache: FrameCache,
        predictor: SegformerPredictor,
        sequence_id: str,
        camera_id: str,
        raw_key: str,
        frames: list[str],
        fps: float,
        completed: int,
        total: int,
    ) -> tuple[int, dict[str, str | int]]:
        timestamps = load_timestamps(self._storage, self._bucket, sequence_id, camera_id)
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            completed = self._infer_missing_frames(
                tracker=tracker,
                cache=cache,
                predictor=predictor,
                camera_id=camera_id,
                raw_key=raw_key,
                raw_video_path=tmp_path / "raw.mp4",
                frames=frames,
                completed=completed,
                total=total,
            )

            video_path = tmp_path / "result.mp4"
            timestamps_path = tmp_path / "timestamps.json"
            self._render_camera_outputs(
                tracker=tracker,
                cache=cache,
                sequence_id=sequence_id,
                camera_id=camera_id,
                frames=frames,
                timestamps=timestamps,
                fps=fps,
                video_path=video_path,
                timestamps_path=timestamps_path,
            )

            out_video_key = result_video_key(sequence_id, camera_id)
            self._storage.fput_object(
                self._bucket,
                out_video_key,
                str(video_path),
                content_type="video/mp4",
            )
            out_timestamps_key = timestamps_json_key(sequence_id, camera_id)
            self._storage.fput_object(
                self._bucket,
                out_timestamps_key,
                str(timestamps_path),
                content_type="application/json",
            )

        return completed, {
            "result_video": out_video_key,
            "timestamps": out_timestamps_key,
            "frame_count": len(frames),
        }

    def _save_sequence_results(
        self,
        sequence_id: str,
        model_id: str,
        fps: float,
        camera_results: dict[str, dict[str, str | int]],
    ) -> None:
        with Session(self._engine) as session:
            sequence = session.get(Sequence, sequence_id)
            if sequence is None:
                return
            existing_info = dict(sequence.info) if isinstance(sequence.info, dict) else {}
            existing_cameras = existing_info.get("cameras", {})
            if not isinstance(existing_cameras, dict):
                existing_cameras = {}

            cameras_info = {
                camera_id: {
                    **(
                        existing_cameras.get(camera_id, {})
                        if isinstance(existing_cameras.get(camera_id), dict)
                        else {}
                    ),
                    **camera_result,
                }
                for camera_id, camera_result in camera_results.items()
            }
            existing_info.pop("frame", None)
            sequence.status = "Segmented"
            sequence.info = {
                **existing_info,
                "model_id": model_id,
                "fps": fps,
                "cameras": cameras_info,
            }
            session.add(sequence)
            session.commit()
