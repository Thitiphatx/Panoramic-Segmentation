"""Centralized S3/MinIO object path builders and validators for pano-segment."""

import os
from pathlib import PurePosixPath

S3_BUCKET = os.getenv("S3_BUCKET", "pano-segment")
RAW_ROOT = "raw"
RESULT_ROOT = "result"

CAMERA_FOLDERS: dict[str, str] = {
    "00": "data_rect",
    "02": "data_rgb",
    "03": "data_rgb",
}
CAMERAS: tuple[str, ...] = tuple(CAMERA_FOLDERS.keys())


def camera_folder(camera_id: str) -> str:
    folder = CAMERA_FOLDERS.get(camera_id)
    if not folder:
        raise ValueError(f"Unsupported camera_id: {camera_id}")
    return folder


def sequence_path(sequence_id: str) -> str:
    return f"{RAW_ROOT}/{sequence_id}"


def camera_images_prefix(sequence_id: str, camera_id: str = "00") -> str:
    return f"{sequence_path(sequence_id)}/image_{camera_id}/{camera_folder(camera_id)}/"


def image_path(sequence_id: str, image_id: str, camera_id: str = "00") -> str:
    return f"{camera_images_prefix(sequence_id, camera_id)}{image_id}.png"


def raw_video_path(sequence_id: str, camera_id: str) -> str:
    return f"{RESULT_ROOT}/{sequence_id}/image_{camera_id}/raw.mp4"


def result_video_path(sequence_id: str, camera_id: str) -> str:
    return f"{RESULT_ROOT}/{sequence_id}/image_{camera_id}/result.mp4"


def timestamps_json_path(sequence_id: str, camera_id: str) -> str:
    return f"{RESULT_ROOT}/{sequence_id}/image_{camera_id}/timestamps.json"


def timestamp_candidates(sequence_id: str, camera_id: str = "00") -> tuple[str, ...]:
    return (
        f"{sequence_path(sequence_id)}/image_{camera_id}/timestamps.txt",
        f"{sequence_path(sequence_id)}/oxts/timestamps.txt",
    )


def relative_object_path(path: str, bucket: str = S3_BUCKET) -> str:
    """Return a bucket-relative object path, accepting legacy bucket prefixes."""
    return path.removeprefix(f"{bucket}/")


def validate_resource_path(path: str, bucket: str = S3_BUCKET) -> str:
    """Normalize and validate a requested storage object path."""
    object_path = relative_object_path(path, bucket)
    parts = PurePosixPath(object_path).parts
    if (
        not object_path
        or "\\" in object_path
        or any(part in {"", ".", ".."} for part in parts)
        or not (
            object_path.startswith(f"{RAW_ROOT}/")
            or object_path.startswith(f"{RESULT_ROOT}/")
            or object_path.startswith("segmented/")
        )
    ):
        raise ValueError(f"Invalid storage path: {path!r}")
    return object_path
