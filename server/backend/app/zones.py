"""Detect digit zones from a device's stored image."""
import logging

import cv2

from . import db
from .detect import Box
from .ingest import image_path

log = logging.getLogger(__name__)


def run_detection(conn, detector, image_dir: str, device_id: str, now: int) -> list[Box] | None:
    """Detect on the device's current image and store the result. None when there is no usable
    image."""
    image = db.get_image(conn, device_id)
    if image is None:
        return None
    img = cv2.imread(image_path(image_dir, device_id), cv2.IMREAD_COLOR)
    if img is None:
        log.warning("image file for %s is missing or unreadable", device_id)
        return None
    boxes = detector.detect(img)
    db.save_zones(conn, device_id, now, image["ts"], detector.name, boxes)
    return boxes
