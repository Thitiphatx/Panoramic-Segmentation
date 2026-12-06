from pydantic import BaseModel


class SegmentModel(BaseModel):
    model_id: str
    name: str


class SegmentModelList(BaseModel):
    models: list[SegmentModel]
