
from typing import Literal
from pydantic import BaseModel

class JobHash(BaseModel):
    status: Literal["Running", "Cancelling", "Queued", "Completed", "Cancelled", "Failed"]
    type: Literal["segment", "storage"]
    model_id: str | None = None
    sequence_id: str | None = None
    total: int = 0
    completed: int = 0
    progress: int = 0
    current_camera: str | None = None
    current_frame: str | None = None
    current_sequence: str | None = None
    inference_time_ms: float | None = None
    created_at: float
    started_at: float | None = None
    finished_at: float | None = None
    lastupdated_at: float | None = None
    stage: str | None = None
    message: str | None = None
    error: str | None = None
    
