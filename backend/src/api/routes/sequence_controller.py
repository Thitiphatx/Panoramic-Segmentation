from fastapi import APIRouter, Depends, HTTPException

from src.dependencies import get_sequence_service
from src.model.sequence import Sequence
from src.schemas.core import ApiResponse
from src.services.sequence_service import SequenceService

router = APIRouter(prefix="/api/sequence", tags=["sequence"])


@router.get("", response_model=ApiResponse[list[Sequence]])
def list_sequences(
    sequence_service: SequenceService = Depends(get_sequence_service),
) -> ApiResponse[list[Sequence]]:
    sequences = sequence_service.get_sequences()
    return ApiResponse(success=True, data=sequences)


@router.get("/{sequence_id}", response_model=ApiResponse[Sequence])
def get_sequence(
    sequence_id: str,
    sequence_service: SequenceService = Depends(get_sequence_service),
) -> ApiResponse[Sequence]:
    sequence = sequence_service.get_sequence(sequence_id)
    if sequence is None:
        raise HTTPException(status_code=404, detail=f"Sequence {sequence_id} not found")
    return ApiResponse(success=True, data=sequence)
