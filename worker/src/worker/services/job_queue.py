"""Shared Redis job queue lifecycle and progress tracking for worker services."""

import time

from redis import Redis

from worker.schemas.job_hash import ACTIVE_JOB_STATUSES, JobHash, TERMINAL_JOB_STATUSES

ACTIVE_JOB_TTL_SECONDS = 7 * 24 * 60 * 60
TERMINAL_JOB_TTL_SECONDS = 300

_CLAIM_JOB_SCRIPT = """
local status = redis.call('hget', KEYS[1], 'status')
if status == 'Cancelling' then
    redis.call('hset', KEYS[1], 'status', 'Cancelled', 'finished_at', ARGV[1], 'updated_at', ARGV[1])
    redis.call('expire', KEYS[1], ARGV[2])
    return 0
end
if status ~= 'Queued' then
    return 0
end
redis.call('hset', KEYS[1], 'status', 'Running', 'started_at', ARGV[1], 'updated_at', ARGV[1])
redis.call('expire', KEYS[1], ARGV[3])
return 1
"""


class JobCancelledError(Exception):
    """Raised when a running job receives a cancellation request."""


def job_key(job_id: str) -> str:
    return f"job:{job_id}"


def recover_interrupted_jobs(redis: Redis) -> None:
    """Requeue interrupted running jobs and finalize cancelled or malformed entries."""
    now = time.time()
    for key in redis.scan_iter(match="job:*"):
        status = redis.hget(key, "status")
        if status in TERMINAL_JOB_STATUSES:
            if redis.ttl(key) < 0:
                redis.expire(key, TERMINAL_JOB_TTL_SECONDS)
            continue

        if status == "Cancelling":
            redis.hset(key, mapping={"status": "Cancelled", "finished_at": now, "updated_at": now})
            redis.expire(key, TERMINAL_JOB_TTL_SECONDS)
        elif status == "Running":
            redis.hset(key, mapping={"status": "Queued", "updated_at": now})
            redis.hdel(key, "started_at", "finished_at", "error")
        elif not status:
            redis.hset(key, mapping={
                "status": "Failed",
                "error": "Job record had no status when the worker restarted",
                "finished_at": now,
                "updated_at": now,
            })
            redis.expire(key, TERMINAL_JOB_TTL_SECONDS)


def claim_job(redis: Redis, job_id: str) -> JobHash | None:
    """Atomically claim a queued job hash and return its validated payload."""
    key = job_key(job_id)
    claimed = redis.eval(
        _CLAIM_JOB_SCRIPT,
        1,
        key,
        str(time.time()),
        TERMINAL_JOB_TTL_SECONDS,
        ACTIVE_JOB_TTL_SECONDS,
    )
    if not claimed:
        return None
    raw = redis.hgetall(key)
    return JobHash.model_validate(raw) if raw else None


class JobTracker:
    """Reads cancellation state and writes uniform progress/terminal updates to Redis."""

    def __init__(self, redis: Redis, job_id: str) -> None:
        self._redis = redis
        self.job_id = job_id
        self.key = job_key(job_id)

    def is_cancelled(self) -> bool:
        return self._redis.hget(self.key, "status") == "Cancelling"

    def check_cancelled(self) -> None:
        if self.is_cancelled():
            raise JobCancelledError(f"Job {self.job_id} cancelled")

    def update(
        self,
        *,
        total: int | None = None,
        completed: int | None = None,
        current_sequence: str | None = None,
        current_camera: str | None = None,
        current_frame: str | None = None,
    ) -> None:
        mapping: dict[str, str | int | float] = {"updated_at": time.time()}
        if total is not None:
            mapping["total"] = total
        if completed is not None:
            mapping["completed"] = completed
        if current_sequence is not None:
            mapping["current_sequence"] = current_sequence
        if current_camera is not None:
            mapping["current_camera"] = current_camera
        if current_frame is not None:
            mapping["current_frame"] = current_frame
        self._redis.hset(self.key, mapping=mapping)
        status = self._redis.hget(self.key, "status")
        if status in ACTIVE_JOB_STATUSES:
            self._redis.expire(self.key, ACTIVE_JOB_TTL_SECONDS)

    def complete(self) -> None:
        self._finish("Completed")

    def cancel(self) -> None:
        self._finish("Cancelled")

    def fail(self, error: str) -> None:
        self._finish("Failed", error=error[:500])

    def _finish(self, status: str, **details: str | float | int) -> None:
        now = time.time()
        self._redis.hset(self.key, mapping={
            "status": status,
            "finished_at": now,
            "updated_at": now,
            **details,
        })
        self._redis.expire(self.key, TERMINAL_JOB_TTL_SECONDS)
