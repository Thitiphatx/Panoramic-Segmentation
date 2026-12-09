"""Typed Redis job hash contract shared with the backend."""

from typing import Literal

from pydantic import BaseModel

JobStatus = Literal["Queued", "Running", "Cancelling", "Completed", "Cancelled", "Failed"]
JobType = Literal["storage", "segment"]

ACTIVE_JOB_STATUSES: frozenset[str] = frozenset({"Queued", "Running", "Cancelling"})
TERMINAL_JOB_STATUSES: frozenset[str] = frozenset({"Completed", "Cancelled", "Failed"})


class JobHash(BaseModel):
    status: JobStatus = "Queued"
    type: JobType
    sequence_id: str | None = None
    model_id: str | None = None
    total: int = 0
    completed: int = 0
    current_sequence: str | None = None
    current_camera: str | None = None
    current_frame: str | None = None
    error: str | None = None
    created_at: float
    updated_at: float | None = None
    started_at: float | None = None
    finished_at: float | None = None
