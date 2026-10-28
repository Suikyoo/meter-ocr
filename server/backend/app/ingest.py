"""MQTT message parsing and storage."""
import json
from collections.abc import Callable
from datetime import datetime, timezone
import logging
import math
import os
import re
import time
from urllib.parse import unquote, urlparse

import cv2
import numpy as np
import paho.mqtt.client as mqtt

from . import db

log = logging.getLogger(__name__)


def parse_topic(prefix: str, topic: str) -> tuple[str, str] | None:
    """Split `<prefix>/<device_id>/<kind>`; None for any other topic."""
    if not topic.startswith(prefix + "/"):
        return None
    parts = topic[len(prefix) + 1:].split("/")
    if len(parts) != 2 or not parts[0] or parts[1] not in ("status", "reading", "image"):
        return None
    return parts[0], parts[1]


MAX_IMAGE_BYTES = 1 << 20
MAX_IMAGE_PIXELS = 4096 * 4096  # decoding allocates width * height bytes or more
_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


def is_safe_device_id(device_id: str) -> bool:
    return bool(_SAFE_ID.fullmatch(device_id))


def jpeg_size(payload: bytes) -> tuple[int, int] | None:
    """Width and height from the JPEG's frame header, without decoding. None if not found."""
    i = 2
    while i + 9 < len(payload):
        if payload[i] != 0xFF:
            return None
        marker = payload[i + 1]
        if marker == 0xFF:
            i += 1
            continue
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            return (int.from_bytes(payload[i + 7:i + 9], "big"),
                    int.from_bytes(payload[i + 5:i + 7], "big"))
        i += 2 + int.from_bytes(payload[i + 2:i + 4], "big")
    return None


def image_path(image_dir: str, device_id: str) -> str:
    return os.path.join(image_dir, f"{device_id}.jpg")


def archive_image(archive_dir: str, device_id: str, payload: bytes, now: int) -> None:
    """Keep a copy of every stored image for later labelling: <dir>/<device>/<YYYY-MM-DD>/
    <device>_<YYYYMMDDTHHMMSSZ>.jpg, UTC. A failure here never blocks ingest."""
    try:
        t = datetime.fromtimestamp(now, timezone.utc)
        folder = os.path.join(archive_dir, device_id, t.strftime("%Y-%m-%d"))
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, f"{device_id}_{t.strftime('%Y%m%dT%H%M%SZ')}.jpg")
        tmp = path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(payload)
        os.replace(tmp, path)
    except OSError:
        log.warning("could not archive image from %s", device_id, exc_info=True)


def handle_image(conn, image_dir: str, device_id: str, payload: bytes, now: int,
                 retained: bool = False, archive_dir: str | None = None) -> bool:
    """Store a device JPEG. Anything that is not a decodable JPEG is dropped and the previous
    image stays. A retained message is the broker replaying an old image on (re)connect: it is
    skipped when it is the stored image, and never counts as the device being seen now."""
    if not is_safe_device_id(device_id):
        log.warning("dropping image: unsafe device id %r", device_id)
        return False
    if len(payload) > MAX_IMAGE_BYTES or payload[:2] != b"\xff\xd8":
        log.warning("dropping image from %s: not a JPEG within %d bytes", device_id,
                    MAX_IMAGE_BYTES)
        return False
    size = jpeg_size(payload)
    if size is None or size[0] * size[1] > MAX_IMAGE_PIXELS:
        log.warning("dropping image from %s: unreadable or oversized frame header %s", device_id,
                    size)
        return False
    img = cv2.imdecode(np.frombuffer(payload, np.uint8), cv2.IMREAD_GRAYSCALE)
    if img is None:
        log.warning("dropping image from %s: cannot decode", device_id)
        return False
    os.makedirs(image_dir, exist_ok=True)
    path = image_path(image_dir, device_id)
    if retained and os.path.isfile(path):
        with open(path, "rb") as f:
            if f.read() == payload:
                return False
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(payload)
    os.replace(tmp, path)
    db.save_image(conn, device_id, now, img.shape[1], img.shape[0], bump_last_seen=not retained)
    if archive_dir:
        archive_image(archive_dir, device_id, payload, now)
    return True


def _is_number(v) -> bool:
    # json.loads turns 1e999 into inf; a non-finite value would break the JSON API for good.
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _reject_constant(name: str):
    raise ValueError(f"non-finite number {name}")


def handle_message(conn, prefix: str, topic: str, payload: bytes, now: int,
                   retained: bool = False, image_dir: str | None = None,
                   archive_dir: str | None = None) -> bool:
    """Returns True when an image was stored."""
    parsed = parse_topic(prefix, topic)
    if parsed is None:
        return False
    device_id, kind = parsed
    if kind == "image":
        return image_dir is not None and handle_image(conn, image_dir, device_id, payload, now,
                                                      retained, archive_dir)
    try:
        data = json.loads(payload, parse_constant=_reject_constant)
    except ValueError:
        log.warning("dropping %s: payload is not JSON", topic)
        return False
    if not isinstance(data, dict):
        log.warning("dropping %s: payload is not an object", topic)
        return False

    if kind == "status":
        online = data.get("online")
        if not isinstance(online, bool):
            log.warning("dropping %s: 'online' is not a boolean", topic)
            return False
        ip = data.get("ip") if isinstance(data.get("ip"), str) else None
        db.upsert_status(conn, device_id, online, ip, now, retained=retained)
        return False

    status = data.get("status")
    if not isinstance(status, str):
        log.warning("dropping %s: missing 'status'", topic)
        return False
    ok = data.get("ok") is True
    value = data.get("value")
    if ok and not _is_number(value):
        log.warning("dropping %s: ok reading without a numeric 'value'", topic)
        return False
    min_conf = data.get("min_conf")
    db.record_reading(conn, device_id, now, ok, status,
                      float(value) if ok else None,
                      str(data.get("raw", "")),
                      float(min_conf) if _is_number(min_conf) else None)
    return False


def parse_broker_url(url: str) -> tuple[str, int, str | None, str | None]:
    u = urlparse(url)
    user = unquote(u.username) if u.username else None
    password = unquote(u.password) if u.password else None
    return u.hostname or "localhost", u.port or 1883, user, password


class MqttIngest:
    """Subscribes to device topics and stores messages. The paho network thread is the only
    SQLite writer."""

    def __init__(self, url: str, prefix: str, db_path: str, image_dir: str | None = None,
                 on_image: Callable[[str], None] | None = None,
                 archive_dir: str | None = None):
        self.image_dir = image_dir
        self.archive_dir = archive_dir
        self.on_image = on_image
        self.host, self.port, user, password = parse_broker_url(url)
        self.prefix = prefix
        self.db_path = db_path
        self.conn = None
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                  client_id=f"meter-server-{os.getpid()}")
        if user:
            self.client.username_pw_set(user, password)
        self.client.reconnect_delay_set(min_delay=1, max_delay=60)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

    def start(self) -> None:
        self.conn = db.connect(self.db_path)
        self.client.connect_async(self.host, self.port, keepalive=30)
        self.client.loop_start()

    def stop(self) -> None:
        self.client.disconnect()
        self.client.loop_stop()
        if self.conn is not None:
            self.conn.close()

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            log.warning("mqtt connect to %s:%s failed: %s", self.host, self.port, reason_code)
            return
        log.info("mqtt connected to %s:%s", self.host, self.port)
        client.subscribe([(f"{self.prefix}/+/status", 1), (f"{self.prefix}/+/reading", 1),
                          (f"{self.prefix}/+/image", 1)])

    def _on_disconnect(self, client, userdata, flags, reason_code, properties):
        log.warning("mqtt disconnected: %s", reason_code)

    def _on_message(self, client, userdata, msg):
        try:
            stored = handle_message(self.conn, self.prefix, msg.topic, msg.payload,
                                    int(time.time()), retained=bool(getattr(msg, "retain", False)),
                                    image_dir=self.image_dir, archive_dir=self.archive_dir)
            if stored and self.on_image is not None:
                self.on_image(parse_topic(self.prefix, msg.topic)[0])
        except Exception:
            log.exception("failed to handle message on %s", msg.topic)
