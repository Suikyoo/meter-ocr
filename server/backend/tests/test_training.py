import os

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import db
from app.ingest import handle_image
from app.main import create_app
from app.settings import Settings
from app.training import save_training_crops
from test_zones import BOXES, FakeDetector, MNL, T0


def gray(w=80, h=60):
    img = np.arange(w * h, dtype=np.uint32).reshape(h, w) % 251
    return img.astype(np.uint8)


def test_crops_are_filed_under_their_class_and_skips_are_counted(tmp_path):
    root = str(tmp_path / "train")
    saved, skipped = save_training_crops(root, "meter-b", 1000, gray(),
                                         [(10, 20, 8, 16), (30, 20, 8, 16), (50, 20, 8, 16)],
                                         ["7", "unsure", "skip"])
    assert (saved, skipped) == (2, 1)
    assert os.listdir(os.path.join(root, "7")) == ["meter-b_1000_01.png"]
    assert os.listdir(os.path.join(root, "unsure")) == ["meter-b_1000_02.png"]
    crop = cv2.imread(os.path.join(root, "7", "meter-b_1000_01.png"), cv2.IMREAD_GRAYSCALE)
    assert crop.shape == (16, 8) and (crop == gray()[20:36, 10:18]).all()  # the raw pixels
    assert not [f for _, _, fs in os.walk(root) for f in fs if f.endswith(".part")]


def test_resaving_a_zone_with_a_new_label_moves_it(tmp_path):
    root = str(tmp_path / "train")
    save_training_crops(root, "meter-b", 1000, gray(), [(10, 20, 8, 16)], ["1"])
    save_training_crops(root, "meter-b", 1000, gray(), [(10, 20, 8, 16)], ["4"])
    assert not os.path.exists(os.path.join(root, "1", "meter-b_1000_01.png"))
    assert os.path.exists(os.path.join(root, "4", "meter-b_1000_01.png"))


def test_bad_labels_write_nothing(tmp_path):
    root = str(tmp_path / "train")
    with pytest.raises(ValueError):
        save_training_crops(root, "meter-b", 1000, gray(), [(1, 1, 8, 8)], ["../x"])
    with pytest.raises(ValueError):
        save_training_crops(root, "meter-b", 1000, gray(), [(1, 1, 8, 8)], ["1", "2"])
    assert not os.path.exists(root)


def make_client(tmp_path, training=True):
    path = str(tmp_path / "t.db")
    images = str(tmp_path / "images")
    conn = db.connect(path)
    db.upsert_status(conn, "meter-b", True, "10.0.0.7", T0)
    ok, buf = cv2.imencode(".jpg", gray(80, 60))
    handle_image(conn, images, "meter-b", buf.tobytes(), T0 + 5)
    conn.close()
    settings = Settings(mqtt_url="mqtt://unused", mqtt_prefix="meter", db_path=path, tz=MNL,
                        static_dir=None, image_dir=images,
                        training_dir=str(tmp_path / "train") if training else None)
    return TestClient(create_app(settings, start_mqtt=False, detector=FakeDetector(BOXES)))


def test_endpoint_saves_the_corrected_labels(tmp_path):
    with make_client(tmp_path) as c:
        zones = c.get("/api/devices/meter-b/zones").json()
        assert zones["training_enabled"] is True
        r = c.post("/api/devices/meter-b/zones/training",
                   json={"photo": zones["image"]["ts"], "labels": ["8", "skip"]})
    assert r.json() == {"saved": 1, "skipped": 1}
    assert os.listdir(tmp_path / "train" / "8") == [f"meter-b_{T0 + 5}_01.png"]


def test_endpoint_refuses_when_off_stale_or_invalid(tmp_path):
    with make_client(tmp_path, training=False) as c:
        z = c.get("/api/devices/meter-b/zones").json()
        assert z["training_enabled"] is False
        r = c.post("/api/devices/meter-b/zones/training", json={"photo": z["image"]["ts"], "labels": ["1", "2"]})
        assert r.status_code == 409 and "TRAINING_HOST_DIR" in r.json()["detail"]
    tmp2 = tmp_path / "b"
    tmp2.mkdir()
    with make_client(tmp2) as c:
        z = c.get("/api/devices/meter-b/zones").json()
        assert c.post("/api/devices/meter-b/zones/training", json={"photo": "2020-01-01T00:00:00+08:00", "labels": ["1", "2"]}).status_code == 409
        assert c.post("/api/devices/meter-b/zones/training", json={"photo": z["image"]["ts"], "labels": ["1"]}).status_code == 422
        assert c.post("/api/devices/nope/zones/training", json={"photo": "x", "labels": []}).status_code == 404
