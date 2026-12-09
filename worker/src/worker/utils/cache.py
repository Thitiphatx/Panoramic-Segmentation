"""Atomic local disk cache for per-frame segmentation masks and metadata."""

import json
import re
import shutil
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image


def _sanitize_segment(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", value)


class FrameCache:
    """Stores per-frame masks and JSON metadata so interrupted jobs can resume."""

    def __init__(self, cache_root: Path, sequence_id: str, model_id: str) -> None:
        self.job_dir = cache_root / _sanitize_segment(sequence_id) / _sanitize_segment(model_id)

    def paths_for(self, camera_id: str, frame_id: str) -> tuple[Path, Path]:
        camera_dir = self.job_dir / f"image_{camera_id}"
        safe_frame_id = _sanitize_segment(frame_id)
        return camera_dir / f"{safe_frame_id}.png", camera_dir / f"{safe_frame_id}.json"

    def load(
        self,
        camera_id: str,
        frame_id: str,
        frame_index: int,
    ) -> tuple[np.ndarray, dict[str, object]] | None:
        mask_path, metadata_path = self.paths_for(camera_id, frame_id)
        try:
            with Image.open(mask_path) as cached_mask:
                mask = np.asarray(cached_mask.convert("L"), dtype=np.uint8)
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            if not isinstance(metadata, dict):
                return None
            if metadata.get("frame_id") != frame_id or metadata.get("frame_index") != frame_index:
                return None
            return mask, metadata
        except (OSError, ValueError, json.JSONDecodeError):
            return None

    def save(
        self,
        camera_id: str,
        frame_id: str,
        mask: np.ndarray,
        metadata: dict[str, object],
    ) -> None:
        mask_path, metadata_path = self.paths_for(camera_id, frame_id)
        mask_path.parent.mkdir(parents=True, exist_ok=True)
        # Replace atomically so an interrupted write never leaves a partial cache entry.
        with tempfile.NamedTemporaryFile(dir=mask_path.parent, suffix=".png", delete=False) as temp_mask:
            temp_mask_path = Path(temp_mask.name)
        with tempfile.NamedTemporaryFile(
            dir=metadata_path.parent,
            suffix=".json",
            mode="w",
            encoding="utf-8",
            delete=False,
        ) as temp_metadata:
            temp_metadata_path = Path(temp_metadata.name)
        try:
            Image.fromarray(mask.astype(np.uint8), mode="L").save(temp_mask_path, format="PNG")
            temp_metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
            temp_mask_path.replace(mask_path)
            temp_metadata_path.replace(metadata_path)
        finally:
            temp_mask_path.unlink(missing_ok=True)
            temp_metadata_path.unlink(missing_ok=True)

    def clear(self) -> None:
        shutil.rmtree(self.job_dir, ignore_errors=True)
