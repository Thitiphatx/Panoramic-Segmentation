from functools import lru_cache
import os

from minio import Minio

from src.utils.utils import env


@lru_cache
def get_minio_client() -> Minio:
    return Minio(
        env("S3_ENDPOINT"),
        access_key=env("S3_ACCESS_KEY"),
        secret_key=env("S3_SECRET_KEY"),
        secure=os.environ.get("S3_USE_SSL", "false").lower() == "true",
    )
