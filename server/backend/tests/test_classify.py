import os

import numpy as np
import pytest

from app.classify import CLASSES, Classifier, crop_box, normalize

MODEL = os.path.join(os.path.dirname(__file__), "..", "..", "models", "digit_classifier.tflite")


def test_normalize_stretches_contrast_and_keeps_flat_crops_dark():
    ramp = np.tile(np.linspace(50, 200, 40, dtype=np.uint8), (60, 1))
    out = normalize(ramp)
    assert out.shape == (32, 20) and out.min() == 0 and out.max() >= 200
    assert normalize(np.full((60, 40), 120, np.uint8)).max() == 0  # no fake digit from noise


def test_crop_box_clamps_to_the_image():
    gray = np.zeros((60, 80), np.uint8)
    assert crop_box(gray, -10, -10, 30, 30).shape == (20, 20)
    assert crop_box(gray, 70, 50, 40, 40).shape == (10, 10)
    assert crop_box(gray, 200, 200, 5, 5).shape == (1, 1)


@pytest.mark.skipif(not os.path.isfile(MODEL), reason="classifier model not present")
def test_classifier_runs_the_firmware_model():
    c = Classifier(MODEL)
    flat = np.full((60, 80), 120, np.uint8)
    digits = c.classify(flat, [(10, 10, 20, 32), (40, 10, 20, 32)])
    assert len(digits) == 2
    assert all(0.0 <= d.conf <= 1.0 for d in digits)
    assert {d.label for d in digits} <= set(CLASSES)
