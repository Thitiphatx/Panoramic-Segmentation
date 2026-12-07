from fastapi import APIRouter, Depends, HTTPException

from src.dependencies import get_sequence_service
from src.schemas.core import ApiResponse
from src.schemas.sequence import SequenceResponse
from src.services.sequence_service import SequenceService

router = APIRouter(prefix="/api/sequence", tags=["sequence"])


@router.get("", response_model=ApiResponse[list[SequenceResponse]])
def list_sequences(
    sequence_service: SequenceService = Depends(get_sequence_service),
) -> ApiResponse[list[SequenceResponse]]:
    sequences = sequence_service.get_sequences()
    return ApiResponse(success=True, data=sequences)


@router.get("/{sequence_id}", response_model=ApiResponse[SequenceResponse])
def get_sequence(
    sequence_id: str,
    sequence_service: SequenceService = Depends(get_sequence_service),
) -> ApiResponse[SequenceResponse]:
    sequence = sequence_service.get_sequence(sequence_id)
    if sequence is None:
        raise HTTPException(status_code=404, detail=f"Sequence {sequence_id} not found")
    return ApiResponse(success=True, data=sequence)

@router.get("/{sequence_id}/csv", response_model=ApiResponse[str])
def get_sequence_csv(
    sequence_id: str,
    sequence_service: SequenceService = Depends(get_sequence_service),
) -> ApiResponse[str]:
    return ApiResponse(success=True, data=sequence_service.get_csv(sequence_id))