import os
from functools import lru_cache

from redis import Redis


@lru_cache
def get_redis_client() -> Redis:
    host = os.environ.get("REDIS_HOST")
    port = os.environ.get("REDIS_PORT")
    if not host or not port:
        raise RuntimeError("REDIS_HOST and REDIS_PORT are required")

    return Redis(
        host=host,
        port=int(port),
        username=os.environ.get("REDIS_USERNAME") or None,
        password=os.environ.get("REDIS_PASSWORD", "redis-dev-password"),
        decode_responses=True,
    )
