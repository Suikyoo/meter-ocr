import os

import cv2
import numpy as np
import pytest

from app import db, ingest
from app.ingest import handle_image, handle_message, image_path, is_safe_device_id, parse_topic


def jpeg(w=64, h=48):
    img = np.full((h, w), 128, np.uint8)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


@pytest.fixture
def conn(tmp_path):
    c = db.connect(str(tmp_path / "test.db"))
    yield c
    c.close()


@pytest.fixture
def image_dir(tmp_path):
    return str(tmp_path / "images")


def test_valid_jpeg_stored(conn, image_dir):
    assert handle_image(conn, image_dir, "meter-a", jpeg(64, 48), 1000) is True
    row = db.get_image(conn, "meter-a")
    assert (row["ts"], row["width"], row["height"]) == (1000, 64, 48)
    assert os.path.getsize(image_path(image_dir, "meter-a")) > 0
    assert db.get_device(conn, "meter-a") is not None


def test_non_jpeg_dropped(conn, image_dir):
    assert handle_image(conn, image_dir, "meter-a", b"hello", 1000) is False
    assert db.get_image(conn, "meter-a") is None


def test_truncated_jpeg_dropped(conn, image_dir):
    assert handle_image(conn, image_dir, "meter-a", jpeg()[:30], 1000) is False
    assert db.get_image(conn, "meter-a") is None


def test_oversize_dropped(conn, image_dir):
    assert handle_image(conn, image_dir, "meter-a", jpeg() + b"\0" * (1 << 20), 1000) is False
    assert db.get_image(conn, "meter-a") is None


@pytest.mark.parametrize("bad", ["../x", ".hidden", "a b", "a/b", "", "-x", "a\\b"])
def test_unsafe_id_dropped(conn, image_dir, bad):
    assert is_safe_device_id(bad) is False
    assert handle_image(conn, image_dir, bad, jpeg(), 1000) is False
    assert not os.path.exists(image_dir) or os.listdir(image_dir) == []


def test_bad_image_keeps_previous(conn, image_dir):
    handle_image(conn, image_dir, "meter-a", jpeg(64, 48), 1000)
    before = open(image_path(image_dir, "meter-a"), "rb").read()
    assert handle_image(conn, image_dir, "meter-a", b"\xff\xd8garbage", 2000) is False
    assert db.get_image(conn, "meter-a")["ts"] == 1000
    assert open(image_path(image_dir, "meter-a"), "rb").read() == before


def test_new_image_replaces_old(conn, image_dir):
    handle_image(conn, image_dir, "meter-a", jpeg(64, 48), 1000)
    handle_image(conn, image_dir, "meter-a", jpeg(32, 24), 2000)
    row = db.get_image(conn, "meter-a")
    assert (row["ts"], row["width"], row["height"]) == (2000, 32, 24)


def test_parse_topic_image():
    assert parse_topic("meter", "meter/meter-a/image") == ("meter-a", "image")


def test_handle_message_routes_image_without_json(conn, image_dir):
    handle_message(conn, "meter", "meter/meter-a/image", jpeg(), 1000, image_dir=image_dir)
    assert db.get_image(conn, "meter-a") is not None


def test_on_image_callback_called_only_when_stored(conn, image_dir):
    seen = []
    m = ingest.MqttIngest("mqtt://localhost:1883", "meter", ":memory:", image_dir,
                          on_image=seen.append)
    m.conn = conn
    msg = lambda payload: type("M", (), {"topic": "meter/meter-a/image", "payload": payload,
                                         "retain": True})()
    m._on_message(None, None, msg(b"junk"))
    assert seen == []
    m._on_message(None, None, msg(jpeg()))
    assert seen == ["meter-a"]


def test_retained_replay_of_same_image_changes_nothing(conn, image_dir):
    handle_image(conn, image_dir, "meter-a", jpeg(64, 48), 1000)
    seen_before = db.get_device(conn, "meter-a")["last_seen"]
    assert handle_image(conn, image_dir, "meter-a", jpeg(64, 48), 9000, retained=True) is False
    assert db.get_image(conn, "meter-a")["ts"] == 1000
    assert db.get_device(conn, "meter-a")["last_seen"] == seen_before


def test_retained_new_image_stored_without_bumping_last_seen(conn, image_dir):
    handle_image(conn, image_dir, "meter-a", jpeg(64, 48), 1000)
    assert handle_image(conn, image_dir, "meter-a", jpeg(32, 24), 9000, retained=True) is True
    assert db.get_image(conn, "meter-a")["width"] == 32
    assert db.get_device(conn, "meter-a")["last_seen"] == 1000


def jpeg_with_declared_size(w, h):
    """A valid small JPEG whose SOF header claims a huge size: decoding it would allocate a lot."""
    data = bytearray(jpeg(16, 16))
    i = data.index(b"\xff\xc0") + 5  # SOF0: marker, length(2), precision(1), then height, width
    data[i:i + 2] = h.to_bytes(2, "big")
    data[i + 2:i + 4] = w.to_bytes(2, "big")
    return bytes(data)


def test_jpeg_size_reads_header():
    from app.ingest import jpeg_size
    assert jpeg_size(jpeg(64, 48)) == (64, 48)
    assert jpeg_size(b"not a jpeg") is None


def test_huge_declared_size_dropped_before_decode(conn, image_dir, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("decoded an oversized image")
    monkeypatch.setattr(ingest.cv2, "imdecode", boom)
    payload = jpeg_with_declared_size(20000, 20000)
    assert handle_image(conn, image_dir, "meter-a", payload, 1000) is False
    assert db.get_image(conn, "meter-a") is None


def test_archive_keeps_every_image(conn, image_dir, tmp_path):
    archive = str(tmp_path / "archive")
    handle_image(conn, image_dir, "meter-a", jpeg(64, 48), 1_700_000_000, archive_dir=archive)
    handle_image(conn, image_dir, "meter-a", jpeg(32, 24), 1_700_000_060, archive_dir=archive)
    folder = os.path.join(archive, "meter-a", "2023-11-14")
    assert sorted(os.listdir(folder)) == ["meter-a_20231114T221320Z.jpg", "meter-a_20231114T221420Z.jpg"]
    assert open(os.path.join(folder, "meter-a_20231114T221320Z.jpg"), "rb").read() == jpeg(64, 48)


def test_archive_skips_dropped_and_replayed_images(conn, image_dir, tmp_path):
    archive = str(tmp_path / "archive")
    handle_image(conn, image_dir, "meter-a", b"hello", 1000, archive_dir=archive)
    handle_image(conn, image_dir, "meter-a", jpeg(), 1000, archive_dir=archive)
    handle_image(conn, image_dir, "meter-a", jpeg(), 2000, retained=True, archive_dir=archive)
    assert len(os.listdir(os.path.join(archive, "meter-a", "1970-01-01"))) == 1


def test_archive_off_by_default_and_failure_does_not_block(conn, image_dir, tmp_path):
    assert handle_image(conn, image_dir, "meter-a", jpeg(), 1000) is True
    assert not (tmp_path / "archive").exists()
    blocked = tmp_path / "blocked"
    blocked.write_text("a file, not a folder")
    assert handle_image(conn, image_dir, "meter-b", jpeg(), 1000, archive_dir=str(blocked)) is True
