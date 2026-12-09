from typing import Literal

from pydantic import BaseModel, ConfigDict

SequenceStatus = Literal["Not Segmented", "Processing", "Segmented"]


class SequenceCameraInfo(BaseModel):
    model_config = ConfigDict(extra="allow")

    raw_video: str = ""
    result_video: str | None = None
    timestamps: str | None = None
    frame_count: int = 0


class SequenceInfo(BaseModel):
    model_config = ConfigDict(extra="allow")

    date: str = ""
    address: str = ""
    frame_count: int = 0
    duration: float = 0.0
    fps: float = 10.0
    model_id: str | None = None
    cameras: dict[str, SequenceCameraInfo] = {}


class SequenceResponse(BaseModel):
    id: str
    status: SequenceStatus
    csv: str = ""
    preview: str
    info: SequenceInfo
