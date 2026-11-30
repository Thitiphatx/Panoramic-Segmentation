from functools import lru_cache
import os
from minio import Minio


@lru_cache
def get_minio_client() -> Minio:
    return Minio(
        os.environ.get("S3_ENDPOINT"),
        access_key=os.environ.get("S3_ACCESS_KEY"),
        secret_key=os.environ.get("S3_SECRET_KEY"),
        secure=os.environ.get("S3_USE_SSL", "false").lower() == "true",
    )
