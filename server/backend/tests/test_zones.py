from zoneinfo import ZoneInfo

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import db
from app.detect import Box
from app.ingest import handle_image
from app.main import create_app
from app.settings import Settings

MNL = ZoneInfo("Asia/Manila")
T0 = 1_800_000_000


def jpeg(w=80, h=60):
    ok, buf = cv2.imencode(".jpg", np.full((h, w), 100, np.uint8))
    assert ok
    return buf.tobytes()


class FakeDetector:
    name = "fake.onnx"

    def __init__(self, boxes):
        self.boxes = boxes
        self.calls = 0

    def detect(self, image):
        self.calls += 1
        return self.boxes


BOXES = [Box(10, 20, 8, 16, 0.91234), Box(30, 20, 8, 16, 0.8)]


def make_client(tmp_path, detector, with_image=True):
    path = str(tmp_path / "t.db")
    images = str(tmp_path / "images")
    conn = db.connect(path)
    db.upsert_status(conn, "meter-b", True, "10.0.0.7", T0)
    db.upsert_status(conn, "meter-noimg", True, None, T0)
    if with_image:
        handle_image(conn, images, "meter-b", jpeg(80, 60), T0 + 5)
    conn.close()
    settings = Settings(mqtt_url="mqtt://unused", mqtt_prefix="meter", db_path=path, tz=MNL,
                        static_dir=None, image_dir=images)
    app = create_app(settings, start_mqtt=False, detector=detector)
    return TestClient(app), app, path


@pytest.fixture
def client(tmp_path):
    c, _, _ = make_client(tmp_path, FakeDetector(BOXES))
    with c:
        yield c


def test_zones_no_image(client):
    body = client.get("/api/devices/meter-noimg/zones").json()
    assert body == {"status": "no_image", "training_enabled": False, "image": None, "detected_at": None, "model": None,
                    "boxes": []}


def test_zones_unknown_device_404(client):
    assert client.get("/api/devices/nope/zones").status_code == 404
    assert client.post("/api/devices/nope/zones/detect").status_code == 404


def test_zones_no_model(tmp_path):
    c, _, _ = make_client(tmp_path, None)
    with c:
        body = c.get("/api/devices/meter-b/zones").json()
    assert body["status"] == "no_model"
    assert body["image"]["width"] == 80 and body["image"]["height"] == 60
    assert body["boxes"] == []


def test_get_runs_detection_once_and_indexes_boxes(tmp_path):
    det = FakeDetector(BOXES)
    c, _, _ = make_client(tmp_path, det)
    with c:
        first = c.get("/api/devices/meter-b/zones").json()
        second = c.get("/api/devices/meter-b/zones").json()
    assert det.calls == 1
    assert first == second
    assert first["status"] == "ok"
    assert first["model"] == "fake.onnx"
    assert [b["index"] for b in first["boxes"]] == [1, 2]
    assert first["boxes"][0] == {"index": 1, "x": 10.0, "y": 20.0, "w": 8.0, "h": 16.0,
                                 "conf": 0.912, "digit": None, "digit_conf": None}


def test_none_found(tmp_path):
    c, _, _ = make_client(tmp_path, FakeDetector([]))
    with c:
        body = c.get("/api/devices/meter-b/zones").json()
    assert body["status"] == "none_found"
    assert body["boxes"] == []


def test_post_detect_reruns(tmp_path):
    det = FakeDetector(BOXES)
    c, _, _ = make_client(tmp_path, det)
    with c:
        c.get("/api/devices/meter-b/zones")
        body = c.post("/api/devices/meter-b/zones/detect").json()
    assert det.calls == 2
    assert body["status"] == "ok"


def test_post_detect_without_image(client):
    body = client.post("/api/devices/meter-noimg/zones/detect").json()
    assert body["status"] == "no_image"


def test_post_detect_without_model(tmp_path):
    c, _, _ = make_client(tmp_path, None)
    with c:
        assert c.post("/api/devices/meter-b/zones/detect").json()["status"] == "no_model"


def test_new_image_invalidates_zones(tmp_path):
    det = FakeDetector(BOXES)
    c, _, path = make_client(tmp_path, det)
    with c:
        c.get("/api/devices/meter-b/zones")
        conn = db.connect(path)
        handle_image(conn, str(tmp_path / "images"), "meter-b", jpeg(40, 30), T0 + 99)
        conn.close()
        body = c.get("/api/devices/meter-b/zones").json()
    assert det.calls == 2
    assert body["image"]["width"] == 40


def test_image_route_serves_jpeg(client):
    r = client.get("/api/devices/meter-b/image")
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/jpeg"
    assert r.headers["cache-control"] == "no-cache"
    assert r.content[:2] == b"\xff\xd8"


def test_image_route_404(client):
    assert client.get("/api/devices/meter-noimg/image").status_code == 404
    assert client.get("/api/devices/nope/image").status_code == 404


def test_on_image_triggers_detection(tmp_path):
    det = FakeDetector(BOXES)
    c, app, path = make_client(tmp_path, det)
    with c:
        app.state.on_image("meter-b")
        app.state.executor.shutdown(wait=True)
        conn = db.connect(path)
        assert db.get_zones(conn, "meter-b") is not None
        conn.close()
    assert det.calls == 1


class BrokenDetector:
    name = "broken.onnx"

    def detect(self, image):
        raise ValueError("bad model output")


def test_detector_failure_gives_no_model_with_image(tmp_path):
    c, _, _ = make_client(tmp_path, BrokenDetector())
    with c:
        get = c.get("/api/devices/meter-b/zones")
        post = c.post("/api/devices/meter-b/zones/detect")
    for r in (get, post):
        assert r.status_code == 200
        assert r.json()["status"] == "no_model"
        assert r.json()["image"]["width"] == 80


def test_no_detector_hides_stored_zones_consistently(tmp_path):
    c, app, path = make_client(tmp_path, FakeDetector(BOXES))
    with c:
        assert c.get("/api/devices/meter-b/zones").json()["status"] == "ok"
        app.state.detector = None
        assert c.get("/api/devices/meter-b/zones").json()["status"] == "no_model"
        assert c.post("/api/devices/meter-b/zones/detect").json()["status"] == "no_model"
