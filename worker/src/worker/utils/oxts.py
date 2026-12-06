"""Helpers for reading KITTI-360 timestamps, OXTS GPS/IMU metadata, and reverse geocoding."""

import json
import logging
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from minio import Minio
from minio.error import S3Error

from worker.utils.paths import oxts_frame_candidates, timestamp_candidates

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


def load_timestamps(storage: Minio, bucket: str, sequence_id: str, camera_id: str = "00") -> list[str]:
    """Read frame timestamp strings for a sequence/camera if available."""
    for object_name in timestamp_candidates(sequence_id, camera_id):
        text = _read_text_object(storage, bucket, object_name)
        if text is not None:
            return [line.strip() for line in text.splitlines() if line.strip()]
    return []


def load_oxts_frame(storage: Minio, bucket: str, sequence_id: str, frame_id: str) -> dict[str, float | int | str]:
    """Read GPS, motion, and receiver metadata for one frame from KITTI-360 OXTS."""
    text = None
    for object_name in oxts_frame_candidates(sequence_id, frame_id):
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
    return gps


def reverse_geocode(lat: float, lon: float, timeout_seconds: float = 5.0) -> str:
    """Resolve a human-readable city/country label from coordinates via Nominatim."""
    query = urlencode({
        "format": "jsonv2",
        "lat": f"{lat:.6f}",
        "lon": f"{lon:.6f}",
        "zoom": 14,
        "accept-language": "en",
    })
    request = Request(
        f"https://nominatim.openstreetmap.org/reverse?{query}",
        headers={"User-Agent": "PanoramicSegmentation/1.0"},
    )
    try:
        with urlopen(request, timeout=timeout_seconds) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (URLError, TimeoutError, ValueError, OSError) as exc:
        logger.warning("Reverse geocoding failed for (%s, %s): %s", lat, lon, exc)
        return ""

    if not isinstance(payload, dict):
        return ""

    address = payload.get("address")
    if isinstance(address, dict):
        locality = (
            address.get("city")
            or address.get("town")
            or address.get("village")
            or address.get("municipality")
            or address.get("county")
        )
        country = address.get("country")
        parts = [part for part in (locality, country) if isinstance(part, str) and part.strip()]
        if parts:
            return ", ".join(parts)

    display_name = payload.get("display_name")
    return display_name if isinstance(display_name, str) else ""
