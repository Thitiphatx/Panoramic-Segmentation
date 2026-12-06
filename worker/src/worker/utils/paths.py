"""Centralized camera definitions and MinIO object key builders."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CameraSpec:
    camera_id: str
    raw_folder: str
    needs_undistort: bool


CAMERAS: tuple[CameraSpec, ...] = (
    CameraSpec(camera_id="00", raw_folder="data_rect", needs_undistort=False),
    CameraSpec(camera_id="02", raw_folder="data_rgb", needs_undistort=True),
    CameraSpec(camera_id="03", raw_folder="data_rgb", needs_undistort=True),
)

RAW_ROOT = "raw"
RESULT_ROOT = "result"


def raw_sequence_prefix() -> str:
    return f"{RAW_ROOT}/"


def raw_frames_prefix(sequence_id: str, camera_id: str, raw_folder: str) -> str:
    return f"{RAW_ROOT}/{sequence_id}/image_{camera_id}/{raw_folder}/"


def preview_image_key(sequence_id: str, frame_id: str, camera_id: str = "00", raw_folder: str = "data_rect") -> str:
    return f"{raw_frames_prefix(sequence_id, camera_id, raw_folder)}{frame_id}.png"


def raw_video_key(sequence_id: str, camera_id: str) -> str:
    return f"{RESULT_ROOT}/{sequence_id}/image_{camera_id}/raw.mp4"


def result_video_key(sequence_id: str, camera_id: str) -> str:
    return f"{RESULT_ROOT}/{sequence_id}/image_{camera_id}/result.mp4"


def timestamps_json_key(sequence_id: str, camera_id: str) -> str:
    return f"{RESULT_ROOT}/{sequence_id}/image_{camera_id}/timestamps.json"


def timestamp_candidates(sequence_id: str, camera_id: str = "00") -> tuple[str, ...]:
    return (
        f"{RAW_ROOT}/{sequence_id}/image_{camera_id}/timestamps.txt",
        f"{RAW_ROOT}/{sequence_id}/oxts/timestamps.txt",
    )


def oxts_data_prefix(sequence_id: str) -> str:
    return f"{RAW_ROOT}/{sequence_id}/oxts/data/"


def oxts_frame_candidates(sequence_id: str, frame_id: str) -> tuple[str, ...]:
    return (
        f"{RAW_ROOT}/{sequence_id}/oxts/data/{frame_id}.txt",
        f"{RAW_ROOT}/{sequence_id}/oxts/{frame_id}.txt",
    )
