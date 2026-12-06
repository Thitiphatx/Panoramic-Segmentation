"""Discover KITTI-360 sequences, undistort fisheye cameras, and sync metadata."""

import hashlib
from io import BytesIO
import logging
import tempfile
import time
from pathlib import Path, PurePosixPath

import cv2
import numpy as np
from minio import Minio
from minio.error import S3Error
from PIL import Image
from sqlalchemy.engine import Engine
from sqlmodel import Session, select

from worker.config import settings
from worker.models.sequence import Sequence
from worker.services.job_queue import JobCancelledError, JobTracker
from worker.utils.oxts import load_oxts_frame, load_timestamps, reverse_geocode
from worker.utils.paths import (
    CAMERAS,
    oxts_data_prefix,
    preview_image_key,
    raw_frames_prefix,
    raw_sequence_prefix,
    raw_video_key,
)
from worker.utils.undistort import Undistorter
from worker.utils.video import MP4VideoWriter

logger = logging.getLogger(__name__)


def _fingerprint(values: list[str]) -> str:
    return hashlib.sha256("\n".join(values).encode("utf-8")).hexdigest()


def _object_exists(storage: Minio, bucket: str, object_name: str) -> bool:
    try:
        storage.stat_object(bucket, object_name)
        return True
    except S3Error as exc:
        if exc.code in {"NoSuchKey", "NoSuchBucket", "NotFound"}:
            return False
        raise


class StorageSyncService:
    """Syncs MinIO raw KITTI-360 sequences into raw.mp4 videos and Postgres metadata."""

    def __init__(self, engine: Engine, storage: Minio) -> None:
        self._engine = engine
        self._storage = storage
        self._bucket = settings.s3_bucket

    def run(self, tracker: JobTracker) -> None:
        try:
            sequence_ids = self._list_sequence_ids()
            discovered: dict[str, dict[str, list[tuple[str, str, str]]]] = {}
            timestamp_map: dict[str, list[str]] = {}
            oxts_fingerprint_map: dict[str, str] = {}

            for sequence_id in sequence_ids:
                tracker.check_cancelled()
                discovered[sequence_id] = {
                    cam.camera_id: self._list_camera_frames(sequence_id, cam.camera_id, cam.raw_folder)
                    for cam in CAMERAS
                }
                timestamp_map[sequence_id] = load_timestamps(self._storage, self._bucket, sequence_id)
                oxts_fingerprint_map[sequence_id] = self._oxts_fingerprint(sequence_id)
                tracker.update(current_sequence=sequence_id)

            total = sum(len(frames) for cameras in discovered.values() for frames in cameras.values())
            completed = 0
            tracker.update(completed=0, total=total)

            made_geocode_call = False
            with Session(self._engine) as session:
                existing = {seq.id: seq for seq in session.exec(select(Sequence)).all()}
                for sequence_id in sequence_ids:
                    tracker.check_cancelled()
                    sequence, completed, geocoded = self._sync_sequence(
                        tracker=tracker,
                        sequence_id=sequence_id,
                        existing_sequence=existing.get(sequence_id),
                        camera_frames=discovered[sequence_id],
                        timestamps=timestamp_map[sequence_id],
                        oxts_fingerprint=oxts_fingerprint_map[sequence_id],
                        completed=completed,
                        total=total,
                        rate_limit_geocode=made_geocode_call,
                    )
                    made_geocode_call = made_geocode_call or geocoded
                    session.add(sequence)

                tracker.check_cancelled()
                tracker.update(completed=total, total=total)
                session.commit()

            tracker.complete()
        except JobCancelledError:
            tracker.cancel()
        except Exception as exc:
            logger.exception("Storage sync %s failed", tracker.job_id)
            tracker.fail(str(exc))

    def _list_sequence_ids(self) -> list[str]:
        prefix = raw_sequence_prefix()
        return sorted(
            item.object_name.removeprefix(prefix).strip("/")
            for item in self._storage.list_objects(self._bucket, prefix=prefix, recursive=False)
            if item.is_dir
        )

    def _list_camera_frames(
        self,
        sequence_id: str,
        camera_id: str,
        raw_folder: str,
    ) -> list[tuple[str, str, str]]:
        prefix = raw_frames_prefix(sequence_id, camera_id, raw_folder)
        frames = [
            (
                PurePosixPath(item.object_name).stem,
                item.object_name,
                f"{item.etag or ''}:{item.size}",
            )
            for item in self._storage.list_objects(self._bucket, prefix=prefix, recursive=False)
            if not item.is_dir and item.object_name.lower().endswith(".png")
        ]
        frames.sort(key=lambda item: item[0])
        return frames

    def _oxts_fingerprint(self, sequence_id: str) -> str:
        prefix = oxts_data_prefix(sequence_id)
        fingerprints = sorted(
            f"{PurePosixPath(item.object_name).name}:{item.etag or ''}:{item.size}"
            for item in self._storage.list_objects(self._bucket, prefix=prefix, recursive=False)
            if not item.is_dir and item.object_name.lower().endswith(".txt")
        )
        return _fingerprint(fingerprints)

    def _load_rgb(self, object_name: str, undistorter: Undistorter | None) -> Image.Image:
        response = self._storage.get_object(self._bucket, object_name)
        try:
            content = response.read()
        finally:
            response.close()
            response.release_conn()

        if undistorter is None:
            return Image.open(BytesIO(content)).convert("RGB")
        bgr = cv2.imdecode(np.frombuffer(content, dtype=np.uint8), cv2.IMREAD_COLOR)
        if bgr is None:
            raise ValueError(f"Could not decode image object {object_name}")
        return Image.fromarray(cv2.cvtColor(undistorter.undistort(bgr), cv2.COLOR_BGR2RGB))

    def _encode_camera_video(
        self,
        tracker: JobTracker,
        sequence_id: str,
        camera_id: str,
        needs_undistort: bool,
        frames: list[tuple[str, str, str]],
        video_key: str,
        completed: int,
        total: int,
    ) -> int:
        undistorter: Undistorter | None = None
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
                    tracker.check_cancelled()
                    image = self._load_rgb(object_name, undistorter)
                    if writer is None:
                        writer = MP4VideoWriter(output, image.width, image.height, settings.video_fps)
                    writer.write_rgb(np.asarray(image, dtype=np.uint8))
                    completed += 1
                    tracker.update(
                        completed=completed,
                        total=total,
                        current_sequence=sequence_id,
                        current_camera=camera_id,
                        current_frame=frame_id,
                    )
            finally:
                if writer is not None:
                    writer.close()

            self._storage.fput_object(self._bucket, video_key, str(output), content_type="video/mp4")
        return completed

    def _resolve_address(
        self,
        sequence_id: str,
        preview_frame_id: str | None,
        previous_info: dict[str, object],
        oxts_fingerprint: str,
        rate_limit_geocode: bool,
    ) -> tuple[str, bool]:
        cached_address = previous_info.get("address")
        if (
            isinstance(cached_address, str)
            and cached_address.strip()
            and previous_info.get("oxts_fingerprint") == oxts_fingerprint
        ):
            return cached_address, False

        if not settings.geocode_enabled or not preview_frame_id:
            return cached_address if isinstance(cached_address, str) else "", False

        oxts = load_oxts_frame(self._storage, self._bucket, sequence_id, preview_frame_id)
        lat = oxts.get("lat")
        lon = oxts.get("lon")
        if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
            return "", False

        if rate_limit_geocode:
            # Courtesy 1 req/s pacing for Nominatim across multiple new sequences.
            time.sleep(1.0)
        resolved = reverse_geocode(float(lat), float(lon), settings.geocode_timeout_seconds)
        return resolved, True

    def _sync_sequence(
        self,
        *,
        tracker: JobTracker,
        sequence_id: str,
        existing_sequence: Sequence | None,
        camera_frames: dict[str, list[tuple[str, str, str]]],
        timestamps: list[str],
        oxts_fingerprint: str,
        completed: int,
        total: int,
        rate_limit_geocode: bool,
    ) -> tuple[Sequence, int, bool]:
        info = dict(existing_sequence.info) if existing_sequence and isinstance(existing_sequence.info, dict) else {}
        previous_cameras = info.get("cameras", {}) if isinstance(info.get("cameras"), dict) else {}
        cameras_info: dict[str, dict[str, object]] = {}

        timestamp_fingerprint = _fingerprint(timestamps)
        sequence_inputs_changed = (
            info.get("timestamp_fingerprint") != timestamp_fingerprint
            or info.get("oxts_fingerprint") != oxts_fingerprint
        )

        for cam in CAMERAS:
            frames = camera_frames[cam.camera_id]
            frame_ids = [frame_id for frame_id, _, _ in frames]
            source_fingerprint = _fingerprint([fp for _, _, fp in frames])
            video_key = raw_video_key(sequence_id, cam.camera_id)
            previous_camera = (
                previous_cameras.get(cam.camera_id, {})
                if isinstance(previous_cameras.get(cam.camera_id), dict)
                else {}
            )
            video_exists = _object_exists(self._storage, self._bucket, video_key)
            source_changed = (
                previous_camera.get("frame_ids") != frame_ids
                or previous_camera.get("source_fingerprint") != source_fingerprint
                or (bool(frames) and not video_exists)
                or (bool(frames) and cam.needs_undistort and previous_camera.get("undistorted") is not True)
            )
            sequence_inputs_changed = sequence_inputs_changed or source_changed

            if not frames and video_exists:
                self._storage.remove_object(self._bucket, video_key)

            if frames and source_changed:
                completed = self._encode_camera_video(
                    tracker=tracker,
                    sequence_id=sequence_id,
                    camera_id=cam.camera_id,
                    needs_undistort=cam.needs_undistort,
                    frames=frames,
                    video_key=video_key,
                    completed=completed,
                    total=total,
                )
            else:
                completed += len(frames)
                tracker.update(
                    completed=completed,
                    total=total,
                    current_sequence=sequence_id,
                    current_camera=cam.camera_id,
                )

            camera_info: dict[str, object] = {
                **previous_camera,
                "raw_video": video_key if frames else "",
                "frame_count": len(frames),
                "frame_ids": frame_ids,
                "source_fingerprint": source_fingerprint,
                "undistorted": cam.needs_undistort,
            }
            if source_changed:
                camera_info.pop("result_video", None)
                camera_info.pop("timestamps", None)
            cameras_info[cam.camera_id] = camera_info

        primary_ids = [frame_id for frame_id, _, _ in camera_frames.get("00", [])]
        frame_count = len(primary_ids)
        address, geocoded = self._resolve_address(
            sequence_id=sequence_id,
            preview_frame_id=primary_ids[0] if primary_ids else None,
            previous_info=info,
            oxts_fingerprint=oxts_fingerprint,
            rate_limit_geocode=rate_limit_geocode,
        )

        if sequence_inputs_changed:
            info.pop("model_id", None)
            for camera_info in cameras_info.values():
                camera_info.pop("result_video", None)
                camera_info.pop("timestamps", None)

        info.pop("frame", None)
        sequence_info: dict[str, object] = {
            **info,
            "frame_count": frame_count,
            "duration": frame_count / settings.video_fps if settings.video_fps else 0,
            "fps": settings.video_fps,
            "date": timestamps[0] if timestamps else "",
            "address": address,
            "timestamp_fingerprint": timestamp_fingerprint,
            "oxts_fingerprint": oxts_fingerprint,
            "cameras": cameras_info,
        }
        preview = preview_image_key(sequence_id, primary_ids[0]) if primary_ids else ""

        if existing_sequence is None:
            sequence = Sequence(
                id=sequence_id,
                status="Not Segmented",
                preview=preview,
                info=sequence_info,
            )
        else:
            existing_sequence.preview = preview
            existing_sequence.info = sequence_info
            if sequence_inputs_changed or existing_sequence.status == "Ready":
                existing_sequence.status = "Not Segmented"
            sequence = existing_sequence

        return sequence, completed, geocoded
