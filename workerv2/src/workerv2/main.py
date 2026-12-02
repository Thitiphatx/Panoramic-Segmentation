import logging
import time

from redis.exceptions import RedisError
import torch

from workerv2.config import settings
from workerv2.core.clients import create_database_engine, create_minio_client, create_redis_client
from workerv2.services.inferer import SegformerPredictor
from workerv2.services.job import claim_job, process_job, recover_interrupted_jobs
from workerv2.services.storage_sync import process_storage_sync


def main() -> None:
    logging.basicConfig(level=settings.log_level)
    logger = logging.getLogger(__name__)
    redis = create_redis_client()

    while True:
        try:
            redis.ping()
            break
        except RedisError:
            logger.warning("Redis unavailable; retrying in %s seconds", settings.redis_retry_seconds)
            time.sleep(settings.redis_retry_seconds)

    engine = create_database_engine()
    storage = create_minio_client()
    recover_interrupted_jobs(redis)
    predictors: dict[str, SegformerPredictor] = {}
    logger.info("Worker ready; polling job hashes")

    while True:
        found_work = False
        for key in redis.scan_iter(match="job:*"):
            if redis.hget(key, "status") != "Queued":
                continue
            item_id = key.removeprefix("job:")
            job = claim_job(redis, item_id)
            if not job:
                continue
            found_work = True
            job_type = job.get("type", "segment")
            try:
                if job_type == "storage":
                    process_storage_sync(item_id, redis, engine, storage)
                elif job_type == "segment":
                    process_job(item_id, job, redis, engine, storage, predictors)
                else:
                    redis.hset(key, mapping={
                        "status": "Failed",
                        "error": f"Unsupported job type: {job_type}",
                        "finished_at": time.time(),
                        "lastupdated_at": time.time(),
                    })
                    redis.expire(key, 300)
            finally:
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
        if not found_work:
            time.sleep(settings.poll_seconds)


if __name__ == "__main__":
    main()
