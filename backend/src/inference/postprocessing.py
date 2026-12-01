from collections import Counter

from PIL import Image

CLASS_PALETTE = {
    0: (128, 64, 128), 1: (244, 35, 232), 2: (70, 70, 70),
    3: (102, 102, 156), 4: (190, 153, 153), 5: (153, 153, 153),
    6: (255, 170, 30), 7: (240, 230, 0), 8: (34, 139, 34),
    9: (152, 251, 152), 10: (135, 206, 235), 11: (220, 20, 60),
    12: (255, 69, 0), 13: (0, 0, 142), 14: (30, 144, 255),
    15: (0, 100, 0), 16: (139, 69, 19), 17: (148, 0, 211),
    18: (255, 20, 147),
}


def class_color(class_id):
    """Return a semantic color, with a stable fallback for unknown IDs."""
    return CLASS_PALETTE.get(
        class_id,
        ((class_id * 37) % 256, (class_id * 67) % 256, (class_id * 97) % 256),
    )


def colorize_mask(mask):
    """Create an RGB mask using a deterministic palette."""
    image = Image.fromarray(mask.astype("uint8"), mode="P")
    palette = []
    for class_id in range(256):
        palette.extend(class_color(class_id))
    image.putpalette(palette)
    return image.convert("RGB")


def class_coverage(mask, labels):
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
