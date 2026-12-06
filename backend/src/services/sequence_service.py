from sqlmodel import Session, select

from src.models.sequence import Sequence
from src.schemas.sequence import SequenceInfo, SequenceResponse, SequenceStatus
from src.services.storage_service import StorageService

_VALID_STATUSES: set[str] = {"Not Segmented", "Processing", "Segmented"}


def _normalize_status(status: str | None) -> SequenceStatus:
    if status in _VALID_STATUSES:
        return status  # type: ignore[return-value]
    return "Not Segmented"


class SequenceService:
    def __init__(self, session: Session, storage: StorageService) -> None:
        self._session = session
        self._storage = storage

    def get_sequences(self) -> list[SequenceResponse]:
        sequences = list(self._session.exec(select(Sequence).order_by(Sequence.id)).all())
        return [self._to_response(sequence) for sequence in sequences]

    def get_sequence(self, sequence_id: str) -> SequenceResponse | None:
        sequence = self._session.get(Sequence, sequence_id)
        if sequence is None:
            return None
        return self._to_response(sequence)

    def _to_response(self, sequence: Sequence) -> SequenceResponse:
        raw_info = dict(sequence.info) if isinstance(sequence.info, dict) else {}
        if "frame_count" not in raw_info:
            legacy_count = raw_info.pop("frame", raw_info.pop("frames", 0))
            raw_info["frame_count"] = int(legacy_count) if isinstance(legacy_count, (int, float)) else 0
        else:
            raw_info.pop("frame", None)
            raw_info.pop("frames", None)

        preview = self._storage.relative_object_path(sequence.preview) if sequence.preview else ""
        return SequenceResponse(
            id=sequence.id,
            status=_normalize_status(sequence.status),
            preview=preview,
            info=SequenceInfo.model_validate(raw_info),
        )
