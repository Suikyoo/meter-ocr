import numpy as np
import pytest

from app.detect import Box, Detector, decode_yolo, order_boxes


def head(rows):
    """Build a YOLOv8 one-class head output (1, 5, N) from (cx, cy, w, h, score) rows."""
    return np.array(rows, np.float32).T[None]


def test_decode_applies_conf_threshold():
    out = head([(100, 100, 20, 40, 0.9), (300, 100, 20, 40, 0.1)])
    boxes = decode_yolo(out, scale=1.0, pad=(0, 0))
    assert len(boxes) == 1
    assert boxes[0].conf == pytest.approx(0.9)


def test_decode_nms_removes_duplicates():
    out = head([(100, 100, 20, 40, 0.9), (101, 100, 20, 40, 0.8), (300, 100, 20, 40, 0.7)])
    boxes = decode_yolo(out, scale=1.0, pad=(0, 0))
    assert sorted(round(b.conf, 1) for b in boxes) == [0.7, 0.9]


def test_decode_undoes_letterbox():
    out = head([(320, 320, 40, 60, 0.9)])
    (b,) = decode_yolo(out, scale=0.5, pad=(0, 80))
    assert (b.x + b.w / 2, b.y + b.h / 2) == pytest.approx((640, 480))
    assert (b.w, b.h) == pytest.approx((80, 120))


def box(x, y, w=20, h=40, conf=0.9):
    return Box(x, y, w, h, conf)


def test_order_left_to_right():
    boxes = [box(300, 100), box(100, 100), box(200, 102)]
    assert [b.x for b in order_boxes(boxes)] == [100, 200, 300]


def test_order_drops_other_row():
    boxes = [box(100 + 40 * i, 100) for i in range(4)] + [box(120, 400)]
    kept = order_boxes(boxes)
    assert len(kept) == 4
    assert all(b.y == 100 for b in kept)


def test_order_drops_size_outliers():
    boxes = [box(100 + 40 * i, 100) for i in range(4)] + [box(300, 110, h=10)]
    assert len(order_boxes(boxes)) == 4


def test_order_empty():
    assert order_boxes([]) == []


def test_detector_missing_model_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        Detector(str(tmp_path / "nope.onnx"))


def test_order_two_rows_of_equal_size_does_not_warn():
    import warnings
    boxes = [box(100 + 40 * i, 100) for i in range(3)] + [box(100 + 40 * i, 300) for i in range(3)]
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        kept = order_boxes(boxes)
    assert len(kept) in (0, 3)
