from typing import Literal

from pydantic import BaseModel

JobStatus = Literal["Queued", "Running", "Cancelling", "Completed", "Cancelled", "Failed"]
JobType = Literal["storage", "segment"]


class JobResponse(BaseModel):
    id: str
    status: JobStatus
    type: JobType
    sequence_id: str | None = None
    model_id: str | None = None
    total: int = 0
    completed: int = 0
    progress: float = 0.0
    current_sequence: str | None = None
    current_camera: str | None = None
    current_frame: str | None = None
    error: str | None = None
    created_at: float
    updated_at: float | None = None
    started_at: float | None = None
    finished_at: float | None = None


class JobList(BaseModel):
    jobs: list[JobResponse]


class JobCreatedResponse(BaseModel):
    job_id: str


class RequestPostJob(BaseModel):
    job_type: JobType
    sequence_id: str | None = None
    model_id: str | None = None
