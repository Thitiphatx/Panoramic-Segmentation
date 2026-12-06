"""Centralized S3/MinIO object path normalization and validation for resource streaming."""

from pathlib import PurePosixPath

from src.core.config import settings

RAW_ROOT = "raw"
RESULT_ROOT = "result"
_ALLOWED_PREFIXES = (f"{RAW_ROOT}/", f"{RESULT_ROOT}/")


def relative_object_path(path: str, bucket: str = settings.s3_bucket) -> str:
    """Return a bucket-relative object path, stripping a legacy bucket prefix if present."""
    return path.removeprefix(f"{bucket}/")


def validate_resource_path(path: str, bucket: str = settings.s3_bucket) -> str:
    """Normalize and validate a requested storage object path against allowed prefixes."""
    object_path = relative_object_path(path, bucket)
    parts = PurePosixPath(object_path).parts
    if (
        not object_path
        or "\\" in object_path
        or any(part in {"", ".", ".."} for part in parts)
        or not object_path.startswith(_ALLOWED_PREFIXES)
    ):
        raise ValueError(f"Invalid storage path: {path!r}")
    return object_path
