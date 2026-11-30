"""Helpers for reading KITTI-360 timestamps and OXTS GPS/IMU metadata from MinIO."""

import logging

from minio import Minio
from minio.error import S3Error

logger = logging.getLogger(__name__)

_OXTS_FIELDS = (
    "lat", "lon", "alt", "roll", "pitch", "yaw", "vn", "ve", "vf", "vl",
    "vu", "ax", "ay", "az", "af", "al", "au", "wx", "wy", "wz", "wf",
    "wl", "wu", "pos_accuracy", "vel_accuracy", "navstat", "numsats", "posmode",
    "velmode", "orimode",
)


def _read_text_object(storage: Minio, bucket: str, object_name: str) -> str | None:
    try:
        response = storage.get_object(bucket, object_name)
    except S3Error as exc:
        if exc.code in {"NoSuchKey", "NoSuchBucket"}:
            return None
        raise
    try:
        return response.read().decode("utf-8-sig")
    finally:
        response.close()
        response.release_conn()


def load_timestamps(storage: Minio, bucket: str, sequence_id: str, camera_id: str) -> list[str]:
    """Read frame timestamp strings for a sequence/camera if available."""
    candidates = (
        f"raw/{sequence_id}/image_{camera_id}/timestamps.txt",
        f"raw/{sequence_id}/oxts/timestamps.txt",
    )
    for object_name in candidates:
        text = _read_text_object(storage, bucket, object_name)
        if text is not None:
            return [line.strip() for line in text.splitlines() if line.strip()]
    return []


def load_oxts_frame(storage: Minio, bucket: str, sequence_id: str, frame_id: str) -> dict[str, float | int | str]:
    """Read GPS, motion, and receiver metadata for one frame from KITTI-360 OXTS."""
    candidates = (
        f"raw/{sequence_id}/oxts/data/{frame_id}.txt",
        f"raw/{sequence_id}/oxts/{frame_id}.txt",
    )
    text = None
    for object_name in candidates:
        text = _read_text_object(storage, bucket, object_name)
        if text is not None:
            break

    if text is None:
        return {}

    values = [float(value) for value in text.split()]
    if len(values) < len(_OXTS_FIELDS):
        logger.warning(
            "Invalid OXTS record for %s/%s: expected %d values, got %d",
            sequence_id,
            frame_id,
            len(_OXTS_FIELDS),
            len(values),
        )
        return {}

    gps: dict[str, float | int | str] = {
        name: value for name, value in zip(_OXTS_FIELDS[:25], values[:25])
    }
    gps.update({name: int(value) for name, value in zip(_OXTS_FIELDS[25:], values[25:30])})
    gps["address"] = ""
    return gps
