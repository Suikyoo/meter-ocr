# Digit zone detection — design

## Intent

The firmware classifies digits, but an installer must mark each digit box by hand. The server
instead runs an ML digit detector on a photo from the device and proposes the boxes (initial
recognition zones), in reading order. The web app shows the photo with the boxes drawn on it.

## Goals

- Device publishes a JPEG of its camera view over MQTT.
- Server stores the latest image per device, detects digit boxes with a YOLO ONNX model, orders
  them left to right, and stores them as the device's zones.
- Web app: device page gets tabs **Usage | Zones**. Zones tab shows the photo, numbered boxes with
  confidence, detection time, and a Re-detect button. Professional, in the existing printed-plate
  style (`DESIGN.md`). Phone-first.
- Detector weights are swappable by env var. Missing weights give a clear UI state, not a crash.
- Training bootstraps from synthetic scenes (built from `training/synth.py`) and public CC BY or
  more permissive real data.

## Non-goals

- Editing boxes in the UI, pushing zones to the device, auto-writing the firmware config.
- Multi-row displays (one row assumed). Decimal points and non-digit labels.
- Real-time detection on every reading. Detection runs when an image arrives or on request.

## Anti-goals

- Ship licence-encumbered data or weights without attribution (`CLAUDE.md`).
- A heavy runtime: server uses `onnxruntime`, never torch.

## Decisions (user)

- Image comes from firmware over MQTT.
- YOLO model; no ready weights exist, so bootstrap from synthetic scenes first.
- No Roboflow datasets. Only CC BY or more permissive data, attribution in `README.md`.

## Decisions (mine, to check)

- Topic `<prefix>/<id>/image`, raw JPEG, retained, QoS 1, grayscale SVGA, sent after MQTT connect
  and every `METER_IMAGE_INTERVAL_MIN` minutes (default 60, 0 = boot only).
- Ultralytics used for training only (AGPL-3.0); runtime has no dependency on it.
- Zones are in image pixel coordinates plus image size; UI scales with an SVG viewBox.

## Unknowns

- Whether the YUVA EB boxes are per digit or per display. If per display, they are not used.
- Real-photo accuracy of synthetic-only weights. UI shows per-box confidence.
