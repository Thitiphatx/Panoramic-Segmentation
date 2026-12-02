"""Load a local SegFormer model once and use it for frame predictions."""

from pathlib import Path
from time import perf_counter

import torch
from transformers import SegformerForSemanticSegmentation, SegformerImageProcessor


class SegformerPredictor:
    def __init__(self, model_dir: Path):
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
