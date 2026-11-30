"""Utilities for summarizing and colorizing semantic masks."""

from collections import Counter

import numpy as np
from PIL import Image


def class_coverage(mask: np.ndarray, labels: dict) -> list[dict]:
    counts = Counter(int(value) for value in mask.reshape(-1))
    total = int(mask.size)
    return [
        {
            "class_id": class_id,
            "class_name": str(labels.get(class_id, labels.get(str(class_id), f"class_{class_id}"))),
            "pixel_count": count,
            "percentage": round(count * 100 / total, 4) if total else 0.0,
        }
        for class_id, count in sorted(counts.items())
    ]


def colorize_mask(mask: np.ndarray) -> Image.Image:
    image = Image.fromarray(mask.astype("uint8"), mode="P")
    image.putpalette([
        channel
        for class_id in range(256)
        for channel in (
            (class_id * 37) % 256,
            (class_id * 67) % 256,
            (class_id * 97) % 256,
        )
    ])
    return image.convert("RGB")
