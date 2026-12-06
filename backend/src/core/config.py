"""Application-level reusable settings for the FastAPI backend."""

import os
from dataclasses import dataclass, field

from src.schemas.segment import SegmentModel

SEGMENT_MODELS = tuple(
    SegmentModel(
        model_id=f"segformer-b{variant}-cityscapes",
        name=f"SegFormer B{variant} (Cityscapes)",
    )
    for variant in range(6)
)


@dataclass(frozen=True)
class Settings:
    s3_bucket: str = os.getenv("S3_BUCKET", "pano-segment")
    cors_origins: tuple[str, ...] = tuple(
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
        if origin.strip()
    )
    available_models: tuple[SegmentModel, ...] = field(default_factory=lambda: SEGMENT_MODELS)


settings = Settings()
