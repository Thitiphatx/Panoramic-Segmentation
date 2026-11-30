from typing import Literal

from pydantic import BaseModel


class JobList(BaseModel):
    jobs: list[dict[str, object]]

class RequestPostJob(BaseModel):
    job_type: Literal["storage", "segment"]
    sequence_id: str | None = None
    model_id: str | None = None