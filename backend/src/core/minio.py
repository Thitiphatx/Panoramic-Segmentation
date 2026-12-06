import os
from functools import lru_cache

from minio import Minio


@lru_cache
def get_minio_client() -> Minio:
    endpoint = os.environ.get("S3_ENDPOINT")
    access_key = os.environ.get("S3_ACCESS_KEY")
    secret_key = os.environ.get("S3_SECRET_KEY")
    if not endpoint or not access_key or not secret_key:
        raise RuntimeError("S3_ENDPOINT, S3_ACCESS_KEY, and S3_SECRET_KEY are required")

    return Minio(
        endpoint,
        access_key=access_key,
        secret_key=secret_key,
        secure=os.environ.get("S3_USE_SSL", "false").lower() == "true",
    )
