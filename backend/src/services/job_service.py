import time
import uuid
from typing import Literal

from redis import Redis

from src.schemas.job import JobResponse, JobStatus, JobType, RequestPostJob

ACTIVE_JOB_TTL_SECONDS = 7 * 24 * 60 * 60
_VALID_STATUSES: set[str] = {"Queued", "Running", "Cancelling", "Completed", "Cancelled", "Failed"}

_STALE_JOB_CLEANUP_SCRIPT = """
local status = redis.call('hget', KEYS[1], 'status')
if status ~= 'Running' and status ~= 'Cancelling' then
    return 0
end
local heartbeat = redis.call('hget', KEYS[1], 'updated_at')
    or redis.call('hget', KEYS[1], 'started_at')
    or redis.call('hget', KEYS[1], 'created_at')
if heartbeat and tonumber(heartbeat) < tonumber(ARGV[1]) then
    return redis.call('del', KEYS[1])
end
return 0
"""


class JobService:
    HEARTBEAT_TIMEOUT_SECONDS = 60 * 60

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    def create_job(self, request: RequestPostJob) -> str:
        job_id = str(uuid.uuid4())
        now = time.time()
        values: dict[str, str | float | int] = {
            "status": "Queued",
            "type": request.job_type,
            "created_at": now,
            "updated_at": now,
            "completed": 0,
            "total": 0,
        }
        if request.model_id:
            values["model_id"] = request.model_id
        if request.sequence_id:
            values["sequence_id"] = request.sequence_id

        key = f"job:{job_id}"
        self._redis.hset(key, mapping=values)
        self._redis.expire(key, ACTIVE_JOB_TTL_SECONDS)
        return job_id

    def list_jobs(self) -> list[JobResponse]:
        jobs: list[JobResponse] = []
        cutoff = time.time() - self.HEARTBEAT_TIMEOUT_SECONDS

        for key in self._redis.scan_iter(match="job:*"):
            values = self._redis.hgetall(key)
            if not values:
                continue

            status = values.get("status", "Queued")
            heartbeat = (
                self._as_float(values.get("updated_at"))
                or self._as_float(values.get("started_at"))
                or self._as_float(values.get("created_at"))
            )
            if status in {"Running", "Cancelling"} and heartbeat is not None and heartbeat < cutoff:
                if self._redis.eval(_STALE_JOB_CLEANUP_SCRIPT, 1, key, str(cutoff)):
                    continue

            jobs.append(self._to_job_response(key.removeprefix("job:"), values))

        jobs.sort(key=lambda job: job.created_at, reverse=True)
        return jobs

    def cancel_job(self, job_id: str) -> Literal["cancelled", "not_found", "already_terminal"]:
        key = f"job:{job_id}"
        status = self._redis.hget(key, "status")
        if not status:
            return "not_found"
        if status in {"Completed", "Failed", "Cancelled"}:
            return "already_terminal"

        self._redis.hset(key, mapping={"status": "Cancelling", "updated_at": time.time()})
        return "cancelled"

    @staticmethod
    def _as_float(value: object) -> float | None:
        try:
            return float(value) if value not in (None, "") else None
        except (TypeError, ValueError):
            return None

    @classmethod
    def _to_job_response(cls, job_id: str, values: dict[str, str]) -> JobResponse:
        raw_status = values.get("status", "Queued")
        status: JobStatus = raw_status if raw_status in _VALID_STATUSES else "Queued"  # type: ignore[assignment]
        raw_type = values.get("type", "segment").lower()
        job_type: JobType = "storage" if raw_type == "storage" else "segment"

        completed = int(cls._as_float(values.get("completed")) or 0)
        total = int(cls._as_float(values.get("total")) or 0)
        if status == "Completed":
            progress = 100.0
        elif total > 0:
            progress = min(100.0, max(0.0, round(completed * 100 / total, 2)))
        else:
            progress = 0.0

        return JobResponse(
            id=job_id,
            status=status,
            type=job_type,
            sequence_id=values.get("sequence_id") or None,
            model_id=values.get("model_id") or None,
            total=total,
            completed=completed,
            progress=progress,
            current_sequence=values.get("current_sequence") or None,
            current_camera=values.get("current_camera") or None,
            current_frame=values.get("current_frame") or None,
            error=values.get("error") or None,
            created_at=cls._as_float(values.get("created_at")) or 0.0,
            updated_at=cls._as_float(values.get("updated_at")),
            started_at=cls._as_float(values.get("started_at")),
            finished_at=cls._as_float(values.get("finished_at")),
        )
