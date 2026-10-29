"""Classify each digit box with the int8 model the firmware runs (server/models/digit_classifier.tflite,
extracted from firmware/main/model_data.cc). Preprocessing mirrors training/common.py."""
import threading
from dataclasses import dataclass

import cv2
import numpy as np

CLASSES = ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "blank", "unsure"]
IMG_W = 20
IMG_H = 32
MIN_RANGE = 80


@dataclass(frozen=True)
class Digit:
    label: str
    conf: float


def normalize(crop: np.ndarray) -> np.ndarray:
    """Resize a grayscale crop to IMG_W x IMG_H and contrast-stretch it to uint8."""
    img = cv2.resize(crop, (IMG_W, IMG_H), interpolation=cv2.INTER_AREA)
    lo = int(img.min())
    rng = max(int(img.max()) - lo, MIN_RANGE)
    return np.clip((img.astype(np.int32) - lo) * 255 // rng, 0, 255).astype(np.uint8)


def crop_box(gray: np.ndarray, x: float, y: float, w: float, h: float) -> np.ndarray:
    ih, iw = gray.shape[:2]
    x0 = min(max(int(round(x)), 0), iw - 1)
    y0 = min(max(int(round(y)), 0), ih - 1)
    x1 = min(max(int(round(x + w)), x0 + 1), iw)
    y1 = min(max(int(round(y + h)), y0 + 1), ih)
    return gray[y0:y1, x0:x1]


class Classifier:
    def __init__(self, model_path: str):
        from ai_edge_litert.interpreter import Interpreter
        self.name = model_path.replace("\\", "/").rsplit("/", 1)[-1]
        self._lock = threading.Lock()  # an interpreter is not thread safe
        self._interp = Interpreter(model_path=model_path)
        self._interp.allocate_tensors()
        self._in = self._interp.get_input_details()[0]
        self._out = self._interp.get_output_details()[0]
        if tuple(self._in["shape"]) != (1, IMG_H, IMG_W, 1) or self._out["shape"][-1] != len(CLASSES):
            raise ValueError(f"unexpected classifier shape {self._in['shape']} -> {self._out['shape']}")

    def _probs(self, pixels: np.ndarray) -> np.ndarray:
        scale, zero = self._in["quantization"]
        q = np.clip(np.rint(pixels / 255.0 / scale) + zero, -128, 127).astype(np.int8)
        with self._lock:
            self._interp.set_tensor(self._in["index"], q.reshape(1, IMG_H, IMG_W, 1))
            self._interp.invoke()
            raw = self._interp.get_tensor(self._out["index"])[0].astype(np.float32)
        oscale, ozero = self._out["quantization"]
        return (raw - ozero) * oscale

    def classify(self, gray: np.ndarray, boxes) -> list[Digit]:
        """One Digit per (x, y, w, h) box, in the order given."""
        out = []
        for x, y, w, h in boxes:
            probs = self._probs(normalize(crop_box(gray, x, y, w, h)))
            k = int(np.argmax(probs))
            out.append(Digit(CLASSES[k], float(min(max(probs[k], 0.0), 1.0))))
        return out
