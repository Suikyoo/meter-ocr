"""Push digit zones to a meter by doing what its own setup page does: read /api/config, change
the digit boxes, and POST the whole config back."""
import ipaddress
import json
import urllib.error
import urllib.request

MAX_DIGITS = 18  # the firmware rejects more than this
MIN_SIDE = 4


class DeviceError(Exception):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def check_ip(ip: str | None) -> str:
    """Only private LAN addresses: the ip comes from an unauthenticated MQTT message."""
    if not ip:
        raise DeviceError("The meter has not reported an IP address yet.", 409)
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        raise DeviceError("The meter reported an invalid IP address.", 409)
    if addr.version != 4 or not addr.is_private or addr.is_loopback or addr.is_link_local \
            or addr.is_unspecified or addr.is_multicast:
        raise DeviceError("The meter's IP address is not a private LAN address.", 409)
    return ip


def to_rects(boxes, width: int, height: int) -> list[dict]:
    """Detector boxes (x, y, w, h floats) as the integer rectangles the firmware accepts."""
    rects = []
    for x, y, w, h in boxes[:MAX_DIGITS]:
        x0 = min(max(int(round(x)), 0), max(width - MIN_SIDE, 0))
        y0 = min(max(int(round(y)), 0), max(height - MIN_SIDE, 0))
        rects.append({"x": x0, "y": y0,
                      "w": max(MIN_SIDE, min(int(round(w)), width - x0)),
                      "h": max(MIN_SIDE, min(int(round(h)), height - y0))})
    return rects


def _request(url: str, data: bytes | None, timeout: float) -> bytes:
    req = urllib.request.Request(url, data=data, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return res.read(65536)
    except urllib.error.HTTPError as e:
        detail = e.read(200).decode("utf-8", "replace").strip()
        raise DeviceError(f"The meter refused the zones: {detail or e.reason}.")
    except (urllib.error.URLError, OSError, TimeoutError):
        raise DeviceError("Could not reach the meter. Check that it is on and on the same network.")


def apply_zones(ip: str, boxes, width: int, height: int, timeout: float = 5.0) -> dict:
    """Set the meter's digit zones and return the config it now holds."""
    base = f"http://{check_ip(ip)}"
    try:
        config = json.loads(_request(f"{base}/api/config", None, timeout))
    except ValueError:
        raise DeviceError("The meter returned a config this server cannot read.")
    rects = to_rects(boxes, width, height)
    if not rects:
        raise DeviceError("There are no zones to set.", 409)
    config["digits"] = rects
    config["decimals"] = min(int(config.get("decimals") or 0), len(rects))
    _request(f"{base}/api/config", json.dumps(config).encode(), timeout)
    return config
