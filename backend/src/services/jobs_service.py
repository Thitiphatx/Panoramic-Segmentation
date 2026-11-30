import time
import uuid

from redis import Redis

from src.schemas.job import RequestPostJob


class JobService:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis
        

    def create_job(self, request: RequestPostJob) -> str:
        job_id = str(uuid.uuid4())
        
        job_key = f"job:{job_id}"
        values: dict[str, str | float] = {
            "status": "Queued",
            "type": request.job_type,
            "created_at": time.time(),
        }
        if request.model_id:
            values["model_id"] = request.model_id
        if request.sequence_id:
            values["sequence_id"] = request.sequence_id
        self._redis.hset(job_key, mapping=values)
        return job_id

    def check_job_status(self, job_id: str) -> dict[str, str]:
        return self._redis.hgetall(f"job:{job_id}")

    def list_jobs(self) -> list[dict[str, object]]:
        jobs = []
        for key in self._redis.scan_iter(match="job:*"):
            job = self._redis.hgetall(key)
            if job:
                job["job_id"] = key.removeprefix("job:")
                jobs.append(job)
        return sorted(jobs, key=lambda job: float(job.get("created_at", 0)), reverse=True)

    def cancel_job(self, job_id: str) -> bool:
        key = f"job:{job_id}"
        status = self._redis.hget(key, "status")
        if not status or status in {"Completed", "Failed", "Cancelled"}:
            return False
        self._redis.hset(key, mapping={"status": "Cancelling", "cancel_requested": 1})
        return True
