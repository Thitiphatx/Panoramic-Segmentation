from dataclasses import dataclass
from pydantic import BaseModel


class SegmentModel(BaseModel):
    model_id: str
    name: str


class SegmentModelList(BaseModel):
    models: list[SegmentModel]
    
    
@dataclass(frozen=True)
class CameraSpec:
    camera_id: str
    raw_folder: str
    needs_undistort: bool    
    
CAMERAS: tuple[CameraSpec, ...] = (
    CameraSpec(camera_id="00", raw_folder="data_rect", needs_undistort=False),
    CameraSpec(camera_id="02", raw_folder="data_rgb", needs_undistort=True),
    CameraSpec(camera_id="03", raw_folder="data_rgb", needs_undistort=True),
)
