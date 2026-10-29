import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app import db, device_config
from app.device_config import DeviceError, apply_zones, check_ip, to_rects
from test_zones import BOXES, FakeDetector, T0, make_client

DEVICE_CONFIG = {"display": "lcd", "digits": [{"x": 1, "y": 2, "w": 10, "h": 20}], "decimals": 3,
                 "anchor": {"x": 5, "y": 5, "w": 30, "h": 30}, "max_rate_per_hour": 0,
                 "min_confidence": 0.8, "interval_s": 60}


@pytest.fixture
def device():
    """A stand-in for the meter's HTTP server."""
    state = {"config": dict(DEVICE_CONFIG), "posts": [], "fail": None}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            body = json.dumps(state["config"]).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            raw = self.rfile.read(int(self.headers["Content-Length"]))
            if state["fail"]:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(state["fail"].encode())
                return
            state["posts"].append(json.loads(raw))
            state["config"] = state["posts"][-1]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"{}")

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    state["addr"] = f"127.0.0.1:{server.server_port}"
    yield state
    server.shutdown()


@pytest.fixture(autouse=True)
def allow_loopback(monkeypatch):
    monkeypatch.setattr(device_config, "check_ip", lambda ip: ip)


def test_to_rects_rounds_clamps_and_limits():
    rects = to_rects([(10.4, 20.6, 8.2, 16.7), (-5, 55, 100, 100)], 80, 60)
    assert rects[0] == {"x": 10, "y": 21, "w": 8, "h": 17}
    assert rects[1] == {"x": 0, "y": 55, "w": 80, "h": 5}
    assert len(to_rects([(0, 0, 10, 10)] * 30, 80, 60)) == 18


@pytest.mark.parametrize("ip", [None, "", "nonsense", "8.8.8.8", "127.0.0.1", "169.254.1.1", "::1"])
def test_check_ip_refuses_non_lan_addresses(ip, monkeypatch):
    monkeypatch.undo()
    with pytest.raises(DeviceError):
        check_ip(ip)
    assert check_ip("192.168.0.108") == "192.168.0.108"


def test_apply_zones_keeps_the_rest_of_the_config(device):
    apply_zones(device["addr"], [(10, 20, 8, 16), (30, 20, 8, 16)], 80, 60)
    sent = device["posts"][0]
    assert sent["digits"] == [{"x": 10, "y": 20, "w": 8, "h": 16}, {"x": 30, "y": 20, "w": 8, "h": 16}]
    assert sent["anchor"] == DEVICE_CONFIG["anchor"] and sent["interval_s"] == 60
    assert sent["decimals"] == 2  # cannot exceed the digit count


def test_apply_zones_reports_unreachable_and_refused(device):
    with pytest.raises(DeviceError, match="Could not reach"):
        apply_zones("127.0.0.1:1", [(0, 0, 10, 10)], 80, 60, timeout=1)
    device["fail"] = "invalid config"
    with pytest.raises(DeviceError, match="refused.*invalid config"):
        apply_zones(device["addr"], [(0, 0, 10, 10)], 80, 60)


def _client(tmp_path, ip):
    c, app, path = make_client(tmp_path, FakeDetector(BOXES))
    conn = db.connect(path)
    db.upsert_status(conn, "meter-b", True, ip, T0)
    conn.execute("UPDATE devices SET ip = ? WHERE id = 'meter-b'", (ip,))
    conn.commit()
    conn.close()
    return c


def test_apply_endpoint_sets_the_suggested_zones(tmp_path, device):
    with _client(tmp_path, device["addr"]) as c:
        assert c.get("/api/devices/meter-b/zones").json()["status"] == "ok"
        body = c.post("/api/devices/meter-b/zones/apply").json()
    assert body["applied"] == 2
    assert device["posts"][0]["digits"][0] == {"x": 10, "y": 20, "w": 8, "h": 16}


def test_apply_endpoint_errors(tmp_path, device):
    with _client(tmp_path, device["addr"]) as c:
        assert c.post("/api/devices/nope/zones/apply").status_code == 404
        # nothing detected yet for the photo
        assert c.post("/api/devices/meter-noimg/zones/apply").status_code == 409
        c.get("/api/devices/meter-b/zones")
        device["fail"] = "bad body size"
        r = c.post("/api/devices/meter-b/zones/apply")
    assert r.status_code == 502 and "bad body size" in r.json()["detail"]


def test_apply_endpoint_needs_a_device_ip(tmp_path, monkeypatch):
    monkeypatch.undo()
    with _client(tmp_path, None) as c:
        c.get("/api/devices/meter-b/zones")
        r = c.post("/api/devices/meter-b/zones/apply")
    assert r.status_code == 409 and "IP" in r.json()["detail"]
