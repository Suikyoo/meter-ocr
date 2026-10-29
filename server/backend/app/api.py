"""JSON API."""
import json
import logging
import os
from datetime import date, datetime
from typing import Literal

import cv2
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import db
from .consumption import bucketize, window
from .detect import Box
from .ingest import image_path
from .device_config import DeviceError, apply_zones
from .training import save_training_crops
from .zones import run_detection

log = logging.getLogger(__name__)
router = APIRouter()
UNIT = "kWh"
Period = Literal["hour", "day", "week", "month", "year"]


def get_conn(request: Request):
    conn = db.connect(request.app.state.settings.db_path)
    try:
        yield conn
    finally:
        conn.close()


def _iso(ts: int | None, tz) -> str | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, tz).isoformat(timespec="seconds")


def _date(d: date | None) -> str | None:
    return None if d is None else d.isoformat()


@router.get("/devices")
def list_devices(request: Request, conn=Depends(get_conn)):
    tz = request.app.state.settings.tz
    return [{
        "id": r["id"],
        "name": r["name"],
        "online": None if r["online"] is None else bool(r["online"]),
        "ip": r["ip"],
        "last_seen": _iso(r["last_seen"], tz),
        "last_value": r["last_value"],
        "last_value_ts": _iso(r["last_value_ts"], tz),
    } for r in db.list_devices(conn)]


@router.get("/devices/{device_id}/consumption")
def device_consumption(device_id: str, request: Request, period: Period = "hour",
                       anchor: date | None = None, conn=Depends(get_conn)):
    device = db.get_device(conn, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="unknown device")
    tz = request.app.state.settings.tz
    now = request.app.state.clock()

    first = db.first_hour(conn, device_id)
    first_year = datetime.fromtimestamp(first, tz).year if first is not None else None
    win = window(period, anchor or now.date(), tz, now, first_year)
    start, end = int(win.start.timestamp()), int(win.end.timestamp())

    values = bucketize(db.hourly_between(conn, device_id, start, end), win)
    first_r, last_r = db.accepted_bounds(conn, device_id, start, end)
    differential = None
    if first_r is not None:
        differential = {
            "start_value": first_r["value"], "start_ts": _iso(first_r["ts"], tz),
            "end_value": last_r["value"], "end_ts": _iso(last_r["ts"], tz),
        }
    current = None
    if device["last_value"] is not None:
        current = {"value": device["last_value"], "ts": _iso(device["last_value_ts"], tz)}

    return {
        "period": period,
        "unit": UNIT,
        "window_start": win.start.isoformat(timespec="seconds"),
        "window_end": win.end.isoformat(timespec="seconds"),
        "prev_anchor": _date(win.prev_anchor),
        "next_anchor": _date(win.next_anchor),
        "buckets": [
            {"start": b.isoformat(timespec="seconds"),
             "consumption": None if v is None else round(v, 6)}
            for b, v in zip(win.buckets, values)
        ],
        "total": round(sum(v for v in values if v is not None), 6),
        "differential": differential,
        "has_reset": db.has_reset(conn, device_id, start, end),
        "current": current,
    }


def _read_digits(request: Request, device_id: str, boxes: list[Box]) -> list:
    """What the server's own classifier reads in each box; None for every box when it cannot."""
    classifier = request.app.state.classifier
    if classifier is None or not boxes:
        return [None] * len(boxes)
    try:
        gray = cv2.imread(image_path(request.app.state.settings.image_dir, device_id),
                          cv2.IMREAD_GRAYSCALE)
        if gray is None:
            return [None] * len(boxes)
        return classifier.classify(gray, [(b.x, b.y, b.w, b.h) for b in boxes])
    except Exception:
        log.exception("digit classification failed for %s", device_id)
        return [None] * len(boxes)


def _zones_body(conn, tz, status: str, image, zones, digits=None, training=False) -> dict:
    boxes = []
    if zones is not None:
        boxes = [Box(*b) for b in json.loads(zones["boxes"])]
    digits = digits if digits is not None else [None] * len(boxes)
    return {
        "status": status,
        "training_enabled": training,
        "image": None if image is None else
        {"ts": _iso(image["ts"], tz), "width": image["width"], "height": image["height"]},
        "detected_at": None if zones is None else _iso(zones["detected_at"], tz),
        "model": None if zones is None else zones["model"],
        "boxes": [{"index": i, "x": round(b.x, 1), "y": round(b.y, 1), "w": round(b.w, 1),
                   "h": round(b.h, 1), "conf": round(b.conf, 3),
                   "digit": None if d is None else d.label,
                   "digit_conf": None if d is None else round(d.conf, 3)}
                  for i, (b, d) in enumerate(zip(boxes, digits), 1)],
    }


def _zones_response(request: Request, conn, device_id: str, force: bool) -> dict:
    if db.get_device(conn, device_id) is None:
        raise HTTPException(status_code=404, detail="unknown device")
    tz = request.app.state.settings.tz
    training = request.app.state.settings.training_dir is not None
    image = db.get_image(conn, device_id)
    if image is None:
        return _zones_body(conn, tz, "no_image", None, None, training=training)
    detector = request.app.state.detector
    if detector is None:
        return _zones_body(conn, tz, "no_model", image, None, training=training)
    zones = db.get_zones(conn, device_id)
    current = zones is not None and zones["image_ts"] == image["ts"]
    if not current or force:
        try:
            boxes = run_detection(conn, detector, request.app.state.settings.image_dir,
                                  device_id, int(request.app.state.clock().timestamp()))
        except Exception:
            # A model that loads but cannot run must not break the page; the photo still shows.
            log.exception("zone detection failed for %s", device_id)
            return _zones_body(conn, tz, "no_model", image, None, training=training)
        if boxes is None:
            return _zones_body(conn, tz, "no_image", None, None, training=training)
        zones = db.get_zones(conn, device_id)
    boxes = [Box(*b) for b in json.loads(zones["boxes"])]
    status = "ok" if boxes else "none_found"
    return _zones_body(conn, tz, status, image, zones, _read_digits(request, device_id, boxes), training=training)


@router.get("/devices/{device_id}/zones")
def device_zones(device_id: str, request: Request, conn=Depends(get_conn)):
    return _zones_response(request, conn, device_id, force=False)


@router.post("/devices/{device_id}/zones/detect")
def detect_zones(device_id: str, request: Request, conn=Depends(get_conn)):
    return _zones_response(request, conn, device_id, force=True)


class TrainingBody(BaseModel):
    photo: str  # the photo's timestamp as the zones response gave it, so a newer photo is refused
    labels: list[str]  # one per zone, left to right: "0".."9", "blank", "unsure" or "skip"


@router.post("/devices/{device_id}/zones/training")
def save_training_data(device_id: str, body: TrainingBody, request: Request,
                       conn=Depends(get_conn)):
    """Crop each labelled zone from the stored photo and file it under its class folder."""
    settings = request.app.state.settings
    if settings.training_dir is None:
        raise HTTPException(status_code=409,
                            detail="Training data is off. Set TRAINING_HOST_DIR and restart the app.")
    if db.get_device(conn, device_id) is None:
        raise HTTPException(status_code=404, detail="unknown device")
    image = db.get_image(conn, device_id)
    zones = db.get_zones(conn, device_id)
    if image is None or zones is None or zones["image_ts"] != image["ts"]:
        raise HTTPException(status_code=409, detail="There are no zones for the latest photo.")
    if body.photo != _iso(image["ts"], settings.tz):
        raise HTTPException(status_code=409, detail="A newer photo arrived. Review the new zones first.")
    gray = cv2.imread(image_path(settings.image_dir, device_id), cv2.IMREAD_GRAYSCALE)
    if gray is None:
        raise HTTPException(status_code=404, detail="no image")
    boxes = [Box(*b) for b in json.loads(zones["boxes"])]
    try:
        saved, skipped = save_training_crops(settings.training_dir, device_id, image["ts"], gray,
                                             [(b.x, b.y, b.w, b.h) for b in boxes], body.labels)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except OSError:
        log.exception("could not write training data for %s", device_id)
        raise HTTPException(status_code=500, detail="Could not write to the training folder.")
    return {"saved": saved, "skipped": skipped}


@router.post("/devices/{device_id}/zones/apply")
def apply_suggested_zones(device_id: str, request: Request, conn=Depends(get_conn)):
    """Set the current suggested zones on the meter, the way its setup page saves them."""
    device = db.get_device(conn, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="unknown device")
    image = db.get_image(conn, device_id)
    zones = db.get_zones(conn, device_id)
    if image is None or zones is None or zones["image_ts"] != image["ts"]:
        raise HTTPException(status_code=409, detail="There are no suggested zones for the latest photo.")
    boxes = [Box(*b) for b in json.loads(zones["boxes"])]
    try:
        config = apply_zones(device["ip"], [(b.x, b.y, b.w, b.h) for b in boxes],
                             image["width"], image["height"])
    except DeviceError as e:
        raise HTTPException(status_code=e.status, detail=str(e))
    return {"applied": len(config["digits"]), "digits": config["digits"]}


@router.get("/devices/{device_id}/image")
def device_image(device_id: str, request: Request, conn=Depends(get_conn)):
    if db.get_device(conn, device_id) is None or db.get_image(conn, device_id) is None:
        raise HTTPException(status_code=404, detail="no image")
    path = image_path(request.app.state.settings.image_dir, device_id)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="no image")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "no-cache"})
