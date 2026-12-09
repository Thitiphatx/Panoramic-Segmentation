import json
import pandas as pd

from io import BytesIO
from src.utils import paths
from sqlmodel import Session, select
from src.models.sequence import Sequence
from src.schemas.segment import CAMERAS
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
        csv = self._storage.relative_object_path(sequence.csv) if sequence.csv else ""
        
        return SequenceResponse(
            id=sequence.id,
            status=_normalize_status(sequence.status),
            csv=csv,
            preview=preview,
            info=SequenceInfo.model_validate(raw_info),
        )
    
    def _generate_csv(self, sequence: Sequence) -> str | None:
        all_frames = []
        for cam in CAMERAS:
            object_path = paths.validate_resource_path(f"result/{sequence.id}/image_{cam.camera_id}/timestamps.json")
            
            try:
                response = self._storage.get_resource(object_path)
                content = response.read() if hasattr(response, 'read') else response
                if isinstance(content, bytes):
                    content = content.decode('utf-8')
                
                timestamps = json.loads(content)
                if isinstance(timestamps, list):
                    for item in timestamps:
                        if isinstance(item, dict):
                            item['camera_id'] = cam.camera_id
                            all_frames.append(item)
                elif isinstance(timestamps, dict):
                    timestamps['camera_id'] = cam.camera_id
                    all_frames.append(timestamps)
                    
            except Exception as e:
                print(f"Warning: Failed to load timestamps for camera {cam.camera_id}: {e}")
                continue
        
        if not all_frames:
            return None
        
        df = pd.json_normalize(all_frames)
        df = df.loc[:, ~df.columns.str.startswith('class_colors.')]
        
        numeric_cols = df.select_dtypes(include=['number']).columns
        df[numeric_cols] = df[numeric_cols].fillna(0)
        
        text_cols = df.select_dtypes(include=['object']).columns
        df[text_cols] = df[text_cols].fillna("")
        
        csv_string = df.to_csv(index=False, encoding="utf-8-sig")
        csv_bytes = csv_string.encode('utf-8-sig')
        
        output_path = paths.validate_resource_path(f"result/{sequence.id}/data.csv")
        self._storage.put_resource(
            output_path,
            data=BytesIO(csv_bytes),
            length=len(csv_bytes),
            content_type='text/csv'
        )
        sequence.csv = output_path
        self._session.commit()
        self._session.refresh(sequence)
        
        return output_path
        
    def get_csv(self, sequence_id: str) -> str | None:
        sequence = self._session.get(Sequence, sequence_id)
        if sequence is None:
            return None
        
        if not sequence.csv:
            return self._generate_csv(sequence)
        return sequence.csv