"""Worker entry point that polls Redis job hashes and dispatches work."""

import logging
import time

import torch
from redis.exceptions import RedisError

from worker.config import settings
from worker.core.clients import create_database_engine, create_minio_client, create_redis_client
from worker.services.inferer import ModelRegistry
from worker.services.job_queue import JobTracker, claim_job, recover_interrupted_jobs
from worker.services.segmentation_service import SegmentationService
from worker.services.storage_sync_service import StorageSyncService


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
    models = ModelRegistry(settings.model_dir)
    storage_sync = StorageSyncService(engine, storage)
    segmentation = SegmentationService(engine, storage, models)

    recover_interrupted_jobs(redis)
    logger.info("Worker ready; polling job hashes")

    while True:
        found_work = False
        for key in redis.scan_iter(match="job:*"):
            if redis.hget(key, "status") != "Queued":
                continue

            job_id = key.removeprefix("job:")
            job = claim_job(redis, job_id)
            if job is None:
                continue

            found_work = True
            tracker = JobTracker(redis, job_id)
            try:
                if job.type == "storage":
                    storage_sync.run(tracker)
                elif job.type == "segment":
                    if not job.sequence_id or not job.model_id:
                        raise ValueError("segment job requires sequence_id and model_id")
                    segmentation.run(tracker, job.sequence_id, job.model_id)
            except Exception as exc:
                logger.exception("Unhandled error in job %s", job_id)
                tracker.fail(str(exc))
            finally:
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()

        if not found_work:
            time.sleep(settings.poll_seconds)


if __name__ == "__main__":
    main()
