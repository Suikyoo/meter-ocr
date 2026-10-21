"""Digit box detection with a one-class YOLO ONNX model."""
import os
from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    w: float
    h: float
    conf: float


def decode_yolo(output: np.ndarray, scale: float, pad: tuple[float, float],
                conf_thres: float = 0.25, iou_thres: float = 0.5) -> list[Box]:
    """Turn a YOLOv8 head (1, 5, N) into boxes in original image pixels.

    `scale` and `pad` are the letterbox parameters: model = original * scale + pad.
    """
    rows = output[0].T
    rows = rows[rows[:, 4] >= conf_thres]
    if len(rows) == 0:
        return []
    cx, cy, w, h, score = rows.T
    x, y = cx - w / 2, cy - h / 2
    keep = cv2.dnn.NMSBoxes(np.stack([x, y, w, h], 1).tolist(), score.tolist(),
                            conf_thres, iou_thres)
    return [Box(float((x[i] - pad[0]) / scale), float((y[i] - pad[1]) / scale),
                float(w[i] / scale), float(h[i] / scale), float(score[i]))
            for i in np.asarray(keep).flatten()]


def order_boxes(boxes: list[Box]) -> list[Box]:
    """Keep the main row of similar-sized boxes and sort it left to right."""
    if not boxes:
        return []
    tol = 0.6 * float(np.median([b.h for b in boxes]))
    # The main row is the one that lines up the most boxes; ties go to the more confident row.
    rows = [[o for o in boxes if abs((o.y + o.h / 2) - (b.y + b.h / 2)) <= tol] for b in boxes]
    row = max(rows, key=lambda r: (len(r), sum(o.conf for o in r)))
    med_h = float(np.median([b.h for b in row]))
    row = [b for b in row if 0.5 * med_h <= b.h <= 2 * med_h]
    return sorted(row, key=lambda b: b.x)


class Detector:
    def __init__(self, model_path: str, input_size: int = 640):
        if not os.path.isfile(model_path):
            raise FileNotFoundError(model_path)
        import onnxruntime as ort
        self.path = model_path
        self.name = os.path.basename(model_path)
        self.size = input_size
        self.session = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
        model_input = self.session.get_inputs()[0]
        self.input_name = model_input.name
        if isinstance(model_input.shape[2], int):  # exported with a fixed size, follow it
            self.size = model_input.shape[2]

    def detect(self, image_bgr: np.ndarray) -> list[Box]:
        if image_bgr.ndim == 2:
            image_bgr = cv2.cvtColor(image_bgr, cv2.COLOR_GRAY2BGR)
        h, w = image_bgr.shape[:2]
        scale = min(self.size / w, self.size / h)
        nw, nh = round(w * scale), round(h * scale)
        px, py = (self.size - nw) / 2, (self.size - nh) / 2
        canvas = np.full((self.size, self.size, 3), 114, np.uint8)
        top, left = int(py), int(px)
        canvas[top:top + nh, left:left + nw] = cv2.resize(image_bgr, (nw, nh))
        blob = canvas[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255
        (output,) = self.session.run(None, {self.input_name: np.ascontiguousarray(blob)})
        return order_boxes(decode_yolo(output, scale, (left, top)))
