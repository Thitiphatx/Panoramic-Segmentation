from sqlmodel import Session, select

from src.model.sequence import Sequence
from src.services.storage_service import StorageService


class SequenceService:
    def __init__(self, session: Session, storage: StorageService) -> None:
        self.session = session
        self.storage = storage

    def get_sequences(self) -> list[Sequence]:
        with self.session as session:
            sequences = list(session.exec(select(Sequence)).all())
            for sequence in sequences:
                if sequence.preview:
                    sequence.preview = self.storage.relative_object_path(sequence.preview)
            return sequences

    def get_sequence(self, sequence_id: str) -> Sequence | None:
        with self.session as session:
            sequence = session.get(Sequence, sequence_id)
            if sequence and sequence.preview:
                sequence.preview = self.storage.relative_object_path(sequence.preview)
            return sequence
