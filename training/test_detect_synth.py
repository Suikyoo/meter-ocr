import hashlib
import os

import numpy as np

from detect_synth import compose_scene, write_yolo_dataset
from synth import render, render_raw

# Recorded from render() before it was refactored into render_raw(). Classifier training
# must not shift.
GOLDEN = {
    3: "47ae9c36fbb0b4b6dbd12ab08e2383a0",
    10: "e2aa81e7008516d2163aee2f651ae313",
    11: "d4cba5f1c27c97aa4a584b7423afc37b",
}


def test_render_unchanged_for_same_seed():
    for cls, digest in GOLDEN.items():
        img = render(np.random.default_rng(0), cls)
        assert hashlib.md5(img.tobytes()).hexdigest() == digest


def test_render_raw_box_inside_canvas():
    canvas, (x, y, w, h) = render_raw(np.random.default_rng(1), 8, neighbours=False)
    assert canvas.dtype == np.uint8
    assert 0 <= x and 0 <= y and w > 0 and h > 0
    assert x + w <= canvas.shape[1] + 1 and y + h <= canvas.shape[0] + 1


def test_scene_boxes_in_bounds():
    rng = np.random.default_rng(2)
    for _ in range(10):
        img, boxes = compose_scene(rng)
        assert img.shape == (600, 800) and img.dtype == np.uint8
        for cx, cy, w, h in boxes:
            assert 0 < w <= 1 and 0 < h <= 1
            assert 0 <= cx - w / 2 and cx + w / 2 <= 1
            assert 0 <= cy - h / 2 and cy + h / 2 <= 1


def test_scene_digit_count_range():
    rng = np.random.default_rng(3)
    counts = {len(compose_scene(rng)[1]) for _ in range(40)}
    assert min(counts) >= 4 and max(counts) <= 8
    assert len(counts) > 1


def test_boxes_are_in_one_row_and_ordered():
    rng = np.random.default_rng(4)
    for _ in range(10):
        _, boxes = compose_scene(rng)
        xs = [b[0] for b in boxes]
        assert xs == sorted(xs)
        cys = [b[1] for b in boxes]
        assert max(cys) - min(cys) < 0.25


def test_boxes_cover_digit_contrast():
    # Pixels inside a box differ more from their surroundings than a random patch does.
    rng = np.random.default_rng(5)
    inside, outside = [], []
    for _ in range(10):
        img, boxes = compose_scene(rng)
        h, w = img.shape
        for cx, cy, bw, bh in boxes:
            x0, x1 = int((cx - bw / 2) * w), int((cx + bw / 2) * w)
            y0, y1 = int((cy - bh / 2) * h), int((cy + bh / 2) * h)
            inside.append(float(img[y0:y1, x0:x1].std()))
        outside.append(float(img[:40, :40].std()))
    assert np.mean(inside) > np.mean(outside)


def test_yolo_dataset_layout(tmp_path):
    yaml_path = write_yolo_dataset(str(tmp_path), n=20, seed=0, val_fraction=0.2)
    assert os.path.isfile(yaml_path)
    train = os.listdir(tmp_path / "images" / "train")
    val = os.listdir(tmp_path / "images" / "val")
    assert len(train) == 16 and len(val) == 4
    label = (tmp_path / "labels" / "train" / (os.path.splitext(train[0])[0] + ".txt")).read_text()
    for line in label.strip().splitlines():
        cls, *vals = line.split()
        assert cls == "0" and len(vals) == 4
    assert "digit" in open(yaml_path).read()
