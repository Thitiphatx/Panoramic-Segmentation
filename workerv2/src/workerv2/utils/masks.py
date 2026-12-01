"""Utilities for summarizing and colorizing semantic masks."""

from collections import Counter

import numpy as np
from PIL import Image

CLASS_PALETTE: dict[int, tuple[int, int, int]] = {
    0: (128, 64, 128),    # road
    1: (244, 35, 232),    # sidewalk
    2: (70, 70, 70),      # building
    3: (102, 102, 156),   # wall
    4: (190, 153, 153),   # fence
    5: (153, 153, 153),   # pole
    6: (255, 170, 30),    # traffic light
    7: (240, 230, 0),     # traffic sign
    8: (34, 139, 34),     # vegetation
    9: (152, 251, 152),   # terrain
    10: (135, 206, 235),  # sky
    11: (220, 20, 60),    # person
    12: (255, 69, 0),     # rider
    13: (0, 0, 142),      # car
    14: (30, 144, 255),   # truck
    15: (0, 100, 0),      # bus
    16: (139, 69, 19),    # train
    17: (148, 0, 211),    # motorcycle
    18: (255, 20, 147),   # bicycle
}


def class_color(class_id: int) -> tuple[int, int, int]:
    """Return the semantic palette color, with a stable fallback for unknown IDs."""
    if class_id in CLASS_PALETTE:
        return CLASS_PALETTE[class_id]
    return ((class_id * 37) % 256, (class_id * 67) % 256, (class_id * 97) % 256)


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
        for channel in class_color(class_id)
    ])
    return image.convert("RGB")
