"""Load local SegFormer models once and run frame predictions."""

import re
from pathlib import Path
from time import perf_counter

import torch
from transformers import SegformerForSemanticSegmentation, SegformerImageProcessor


class SegformerPredictor:
    def __init__(self, model_dir: Path) -> None:
        self.model_dir = model_dir
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.processor = SegformerImageProcessor.from_pretrained(
            str(model_dir), local_files_only=True
        )
        self.model = SegformerForSemanticSegmentation.from_pretrained(
            str(model_dir), local_files_only=True
        ).to(self.device).eval()

    def predict(self, image):
        started = perf_counter()
        inputs = self.processor(images=image, return_tensors="pt")
        inputs = {name: value.to(self.device) for name, value in inputs.items()}
        with torch.inference_mode():
            logits = self.model(**inputs).logits
        mask = torch.nn.functional.interpolate(
            logits,
            size=(image.height, image.width),
            mode="bilinear",
            align_corners=False,
        ).argmax(dim=1)[0]
        elapsed_ms = (perf_counter() - started) * 1000
        mask_array = mask.to(dtype=torch.uint8).cpu().numpy()
        del logits, mask
        return mask_array, elapsed_ms, self.model.config.id2label


class ModelRegistry:
    """Lazy cache of SegFormer predictors keyed by model variant."""

    def __init__(self, model_root: Path) -> None:
        self._model_root = model_root
        self._predictors: dict[str, SegformerPredictor] = {}

    def get(self, model_id: str) -> SegformerPredictor:
        match = re.fullmatch(r"(?:segformer-)?b([0-5])(?:-cityscapes)?", model_id)
        if not match:
            raise ValueError(f"Unsupported model_id: {model_id}")
        variant = f"b{match.group(1)}"
        if variant not in self._predictors:
            model_dir = self._model_root / variant
            if not model_dir.is_dir():
                raise FileNotFoundError(f"Model {model_id} is unavailable at {model_dir}")
            self._predictors[variant] = SegformerPredictor(model_dir)
        return self._predictors[variant]
