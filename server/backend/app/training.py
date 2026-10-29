"""Save corrected digit crops as training data: <root>/<class>/<device>_<photo-ts>_<zone>.png.
The class folder is the annotation, the layout training/train.py --real reads."""
import os

import cv2
import numpy as np

from .classify import CLASSES, crop_box

SKIP = "skip"


def save_training_crops(root: str, device_id: str, photo_ts: int, gray: np.ndarray, boxes,
                        labels: list[str]) -> tuple[int, int]:
    """Write one grayscale PNG per labelled box and return (saved, skipped). Saving the same zone
    of the same photo again replaces the earlier file, even when its class changed."""
    if len(labels) != len(boxes):
        raise ValueError("There must be one label for each zone.")
    for label in labels:
        if label != SKIP and label not in CLASSES:
            raise ValueError(f"Unknown label {label!r}.")
    saved = 0
    for index, ((x, y, w, h), label) in enumerate(zip(boxes, labels), 1):
        if label == SKIP:
            continue
        name = f"{device_id}_{photo_ts}_{index:02d}.png"
        ok, png = cv2.imencode(".png", crop_box(gray, x, y, w, h))
        if not ok:
            raise OSError("could not encode crop")
        for other in CLASSES:  # a corrected zone must not stay filed under its old class
            if other != label:
                try:
                    os.remove(os.path.join(root, other, name))
                except FileNotFoundError:
                    pass
        folder = os.path.join(root, label)
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, name)
        tmp = path + ".part"  # a scraper that skips .part never reads half a file
        with open(tmp, "wb") as f:
            f.write(png.tobytes())
        os.replace(tmp, path)
        saved += 1
    return saved, len(labels) - saved
