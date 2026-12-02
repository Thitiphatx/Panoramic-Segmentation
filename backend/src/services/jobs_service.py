import time
import uuid

from redis import Redis

from src.schemas.job import RequestPostJob


class JobService:
    HEARTBEAT_TIMEOUT_SECONDS = 60 * 60

    def __init__(self, redis: Redis) -> None:
        self._redis = redis
        

    def create_job(self, request: RequestPostJob) -> str:
        job_id = str(uuid.uuid4())
        
        job_key = f"job:{job_id}"
        values: dict[str, str | float] = {
            "status": "Queued",
            "type": request.job_type,
            "created_at": time.time(),
            "completed": 0,
            "total": 0,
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
                status = job.get("status", "Queued")
                heartbeat = self._as_float(job.get("lastupdated_at"))
                if heartbeat is None:
                    heartbeat = self._as_float(job.get("started_at")) or self._as_float(job.get("created_at"))
                if status in {"Running", "Cancelling"} and heartbeat is not None and time.time() - heartbeat > self.HEARTBEAT_TIMEOUT_SECONDS:
                    cutoff = time.time() - self.HEARTBEAT_TIMEOUT_SECONDS
                    removed = self._redis.eval(
                        "local status = redis.call('hget', KEYS[1], 'status') "
                        "if status ~= 'Running' and status ~= 'Cancelling' then return 0 end "
                        "local heartbeat = redis.call('hget', KEYS[1], 'lastupdated_at') "
                        "or redis.call('hget', KEYS[1], 'started_at') "
                        "or redis.call('hget', KEYS[1], 'created_at') "
                        "if heartbeat and tonumber(heartbeat) < tonumber(ARGV[1]) then "
                        "return redis.call('del', KEYS[1]) end return 0",
                        1,
                        key,
                        str(cutoff),
                    )
                    if removed:
                        continue
                jobs.append(self._to_frontend_job(key.removeprefix("job:"), job))
        return sorted(jobs, key=lambda job: float(job.get("created_at", 0)), reverse=True)

    @staticmethod
    def _as_float(value: object) -> float | None:
        try:
            return float(value) if value is not None else None
        except (TypeError, ValueError):
            return None

    @classmethod
    def _to_frontend_job(cls, job_id: str, values: dict[str, str]) -> dict[str, object]:
        completed = int(cls._as_float(values.get("completed")) or 0)
        total = int(cls._as_float(values.get("total")) or 0)
        raw_progress = cls._as_float(values.get("progress"))
        progress = raw_progress if raw_progress is not None else (completed * 100 / total if total else 100 if values.get("status") == "Completed" else 0)
        job_type = values.get("type", "segment")
        return {
            "id": job_id,
            "status": values.get("status", "Queued"),
            "type": "Storage" if job_type.lower() == "storage" else "Segment",
            "model_id": values.get("model_id") or None,
            "sequence_id": values.get("sequence_id") or None,
            "total": total,
            "completed": completed,
            "current_camera": values.get("current_camera") or None,
            "current_frame": values.get("current_frame") or None,
            "inference_time_ms": str(values.get("inference_time_ms", "0")),
            "created_at": str(values.get("created_at", "")),
            "message": values.get("message") or values.get("error") or None,
            "progress": min(100, max(0, progress)),
            "stage": values.get("stage") or None,
            "current_sequence": values.get("current_sequence") or None,
            "error": values.get("error") or None,
        }

    def cancel_job(self, job_id: str) -> bool:
        key = f"job:{job_id}"
        status = self._redis.hget(key, "status")
        if not status or status in {"Completed", "Failed", "Cancelled"}:
            return False
        self._redis.hset(key, mapping={"status": "Cancelling", "cancel_requested": 1, "lastupdated_at": time.time()})
        return True
