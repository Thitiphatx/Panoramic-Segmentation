"""Worker settings read from environment variables."""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    redis_retry_seconds: float = float(os.getenv("REDIS_RETRY_SECONDS", "5"))
    poll_seconds: float = float(os.getenv("WORKER_POLL_SECONDS", "2"))
    s3_bucket: str = os.getenv("S3_BUCKET", "pano-segment")
    model_dir: Path = Path(os.getenv(
        "MODEL_DIR",
        str(Path(__file__).resolve().parent / "data" / "segformer-cityscapes-1024-1024"),
    ))
    calibration_dir: Path = Path(os.getenv(
        "CALIBRATION_DIR",
        str(Path(__file__).resolve().parent / "data" / "calibration"),
    ))
    cache_dir: Path = Path(os.getenv("WORKER_CACHE_DIR", "/workspace/cache"))
    video_fps: float = float(os.getenv("VIDEO_FPS", "10"))
    geocode_enabled: bool = os.getenv("GEOCODE_ENABLED", "true").lower() == "true"
    geocode_timeout_seconds: float = float(os.getenv("GEOCODE_TIMEOUT_SECONDS", "5"))
    log_level: str = os.getenv("LOG_LEVEL", "INFO")


settings = Settings()
