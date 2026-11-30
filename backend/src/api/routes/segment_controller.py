from fastapi import APIRouter

from src.core.config import settings
from src.schemas.core import ApiResponse
from src.schemas.segment import SegmentModelList

router = APIRouter(prefix="/api/segment", tags=["segment"])


@router.get("/models", response_model=ApiResponse[SegmentModelList])
def list_models(
) -> ApiResponse[SegmentModelList]:
    return ApiResponse(
        success=True,
        data=SegmentModelList(models=list(settings.available_models)),
    )
