# Zone Detection Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Device publishes a meter photo over MQTT; the server detects digit boxes with a YOLO ONNX model and the web app shows the photo with ordered boxes on a new Zones tab.

**Architecture:** Firmware publishes a retained JPEG to `<prefix>/<id>/image`. `MqttIngest` stores it on disk plus a `device_images` row, then queues detection on a single worker thread. `app/detect.py` wraps `onnxruntime` (decode, NMS, row filter, left-to-right order). Results go to `device_zones`. Three API routes serve image, zones, re-detect. Svelte device page gets Usage / Zones tabs. `training/` builds synthetic scenes and fine-tunes YOLO, exporting `digits.onnx`.

**Tech Stack:** Python 3.12, FastAPI, SQLite, onnxruntime, opencv-python-headless, numpy, pytest; Svelte 5 + Vite + vitest; ESP-IDF C++; Ultralytics (training only).

**Spec:** `docs/superpowers/specs/2026-10-21-zone-detection-design.md`

## Global Constraints

- Detector runtime deps: `onnxruntime`, `opencv-python-headless`, `numpy`. No torch, no ultralytics in `server/`.
- Data licence: CC BY 4.0 or more permissive. No Roboflow datasets. Every dataset used gets a README "Dataset attribution" entry in the same commit (`CLAUDE.md`).
- Topic: `<prefix>/<id>/image`, payload raw JPEG, retained, QoS 1. Max accepted size 1 MiB.
- Device IDs in file paths must match `^[A-Za-z0-9][A-Za-z0-9_-]*$`; others are dropped.
- Zones coordinates: image pixels (`x`,`y` top-left, `w`,`h`), plus image `width`,`height`. `index` is 1-based, left to right.
- UI: follow `DESIGN.md` tokens (paper, plate, ink, hairlines, Literata, no radius, no shadows). Tap targets ≥ 44px. Status never color-only. Respect `prefers-reduced-motion`. Phone width first (max 640px).
- Zones API `status` values exactly: `ok`, `no_image`, `no_model`, `none_found`.
- Run server tests with `cd server/backend && uv run pytest`; frontend with `cd server/frontend && npm test`.

## Review Focus

- Corrupt or non-JPEG payload on `/image` topic: dropped, logged, no crash, previous image kept.
- Device ID with `..` or `/`-like content in topic: never touches the filesystem outside the image dir.
- Model file missing or invalid: `/zones` returns `no_model`, server still starts.
- Detector returns zero boxes, or overlapping duplicate boxes: `none_found` / NMS dedup.
- Boxes from a second row or stray blobs: only the main row is kept, ordered left to right.
- Image replaced while UI is open: UI shows the new image and boxes together, never a stale mix.
- Re-detect on a device with no image: 404 or `no_image`, not 500.

---

### Task 1: Image storage and ingest

**Files:**
- Modify: `server/backend/app/settings.py`, `server/backend/app/db.py`, `server/backend/app/ingest.py`
- Test: `server/backend/tests/test_images.py`

**Interfaces:**
- Produces: `Settings.image_dir: str` (env `IMAGE_DIR`, default `"images"`), `Settings.detector_model: str | None` (env `DETECTOR_MODEL`).
- Produces: `db.save_image(conn, device_id: str, ts: int, width: int, height: int) -> None`, `db.get_image(conn, device_id) -> sqlite3.Row | None` (`device_id, ts, width, height`).
- Produces: `ingest.is_safe_device_id(s: str) -> bool`, `ingest.image_path(image_dir: str, device_id: str) -> str` (`<dir>/<id>.jpg`).
- Produces: `ingest.handle_image(conn, image_dir: str, device_id: str, payload: bytes, now: int) -> bool` (True if stored). `MqttIngest.__init__` gains `image_dir: str` and optional `on_image: Callable[[str], None] | None` called with device_id after a stored image.
- `parse_topic` accepts kind `image`; `handle_message` routes `image` to `handle_image` before any JSON parsing.

- [ ] **Step 1: Write failing tests** in `test_images.py`: `test_valid_jpeg_stored` (tiny JPEG made with `cv2.imencode`, asserts file exists, row has width/height), `test_non_jpeg_dropped` (payload `b"hello"` → returns False, no row, no file), `test_oversize_dropped` (> 1 MiB), `test_unsafe_id_dropped` (`"../x"`, `".hidden"`, `"a b"`), `test_bad_image_keeps_previous`, `test_parse_topic_image`.
- [ ] **Step 2: Run** `uv run pytest tests/test_images.py -v`. Expected: FAIL (names missing).
- [ ] **Step 3: Implement** the interfaces above. Add `device_images (device_id TEXT PRIMARY KEY, ts INTEGER NOT NULL, width INTEGER NOT NULL, height INTEGER NOT NULL)` to `SCHEMA`. Validate with `cv2.imdecode` (must return an image; JPEG magic `FFD8` required). Write file atomically (temp file + `os.replace`). Subscribe `(f"{prefix}/+/image", 1)` in `_on_connect`. `_touch_device` is called so the device exists. Add `numpy` and `opencv-python-headless` to `pyproject.toml`.
- [ ] **Step 4: Run** full `uv run pytest`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(server): store device images from MQTT`.

### Task 2: Detector module

**Files:**
- Create: `server/backend/app/detect.py`
- Modify: `server/backend/pyproject.toml` (add `onnxruntime`)
- Test: `server/backend/tests/test_detect.py`

**Interfaces:**
- Produces: `@dataclass(frozen=True) Box: x: float, y: float, w: float, h: float, conf: float`.
- Produces: `decode_yolo(output: np.ndarray, scale: float, pad: tuple[float, float], conf_thres: float = 0.25, iou_thres: float = 0.5) -> list[Box]`. `output` is YOLOv8 head shape `(1, 5, N)` (cx, cy, w, h, score; one class); `scale` and `pad` undo the letterbox so boxes are in original image pixels.
- Produces: `order_boxes(boxes: list[Box]) -> list[Box]`: keep the main row, sorted by `x`.
- Produces: `class Detector`: `__init__(model_path: str, input_size: int = 640)` (raises `FileNotFoundError` if missing), `detect(image_bgr: np.ndarray) -> list[Box]` (letterbox, run, `decode_yolo`, `order_boxes`).

- [ ] **Step 1: Write failing tests**: `test_decode_applies_conf_threshold`, `test_decode_nms_removes_duplicates` (two boxes IoU 0.9 → one, higher conf kept), `test_decode_undoes_letterbox` (scale 0.5, pad (0,80): box at model (320,320,40,60) → original (cx 640, cy 480)), `test_order_left_to_right`, `test_order_drops_other_row` (4 boxes at y≈100, 1 at y≈400 → 4 kept), `test_order_drops_size_outliers` (box with height < 0.5× median dropped), `test_order_empty`, `test_detector_missing_model_raises`.
- [ ] **Step 2: Run** `uv run pytest tests/test_detect.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Row rule: median box center-y, keep boxes within 0.6× median height of it, then drop heights outside 0.5×–2× median. NMS with `cv2.dnn.NMSBoxes` or plain numpy. Use `onnxruntime.InferenceSession(path, providers=["CPUExecutionProvider"])`; input is RGB float32 /255, NCHW, letterboxed gray 114.
- [ ] **Step 4: Run** `uv run pytest`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(server): YOLO ONNX digit detector`.

### Task 3: Zones service and API

**Files:**
- Create: `server/backend/app/zones.py`
- Modify: `server/backend/app/db.py`, `server/backend/app/api.py`, `server/backend/app/main.py`, `server/backend/scripts/fake_meter.py`
- Test: `server/backend/tests/test_zones.py`

**Interfaces:**
- Consumes: Task 1 `db.get_image`, `ingest.image_path`, `MqttIngest(on_image=...)`; Task 2 `Detector`, `Box`.
- Produces: table `device_zones (device_id TEXT PRIMARY KEY, detected_at INTEGER NOT NULL, image_ts INTEGER NOT NULL, model TEXT NOT NULL, boxes TEXT NOT NULL)` (boxes = JSON list of `{x,y,w,h,conf}`), `db.save_zones(conn, device_id, detected_at, image_ts, model, boxes: list[Box])`, `db.get_zones(conn, device_id)`.
- Produces: `zones.run_detection(conn, detector, image_dir, device_id, now) -> list[Box] | None` (None when no image).
- Produces: `app.state.detector: Detector | None` (set in `create_app` from `settings.detector_model`; None if unset or load fails, logged) and a single-thread `ThreadPoolExecutor` queued from `on_image`, each job opening its own `db.connect`.
- API (all under `/api/devices/{id}`):
  - `GET /image` → `image/jpeg`, `Cache-Control: no-cache`; 404 if device or image missing.
  - `GET /zones` → `{status, image: {ts, width, height} | null, detected_at, model, boxes: [{index, x, y, w, h, conf}]}` (timestamps ISO in server tz like other routes). `no_image` → no row; `no_model` → image exists, detector None; `none_found` → detection ran, zero boxes.
  - `POST /zones/detect` → same body after running synchronously; 404 unknown device.

- [ ] **Step 1: Write failing tests** with a fake detector (object with `detect(img)` returning fixed boxes) injected via `create_app(..., detector=...)`: `test_zones_no_image`, `test_zones_no_model`, `test_detect_stores_and_orders_index`, `test_none_found`, `test_post_detect_reruns`, `test_post_detect_unknown_device_404`, `test_image_route_serves_jpeg`, `test_image_route_404`, `test_new_image_triggers_detection` (call the on_image callback directly, wait for executor).
- [ ] **Step 2: Run** `uv run pytest tests/test_zones.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** per interfaces. `create_app` gains optional `detector` argument for tests. `fake_meter.py` gains `--image PATH` publishing that JPEG retained to `<prefix>/<id>/image` on connect.
- [ ] **Step 4: Run** `uv run pytest`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(server): zones detection API`.

### Task 4: Firmware image publish

**Files:**
- Modify: `firmware/main/net.h`, `firmware/main/net.cc`, `firmware/main/main.cc`, `firmware/main/Kconfig.projbuild`, `README.md` (MQTT table)

**Interfaces:**
- Produces: `bool mqtt_publish_image(const uint8_t *jpeg, size_t len)` in `net.h`, publishing retained QoS 1 to `<prefix>/<id>/image`; returns false when MQTT is off or not connected.
- Produces: Kconfig `METER_IMAGE_INTERVAL_MIN` (int, 0..1440, default 60; 0 = once after boot).

- [ ] **Step 1: Implement** `mqtt_publish_image` in `net.cc`, with an `s_connected` flag set on `MQTT_EVENT_CONNECTED` and cleared on disconnect.
- [ ] **Step 2: Add `image_task`** in `main.cc` at priority below `reading_task`: wait until connected, `camera_capture(false)`, `frame2jpg(fb, 70, &jpg, &len)`, `camera_release(fb)` before publishing, publish, `free(jpg)`, then sleep the interval (or delete the task when 0). Follow the same capture/convert pattern as `snapshot_get` in `web.cc`.
- [ ] **Step 3: Document** the topic row in the README MQTT table.
- [ ] **Step 4: Verify** compile with `idf.py build` if ESP-IDF is installed; otherwise state "not compiled" in the commit body and final report. Hardware check: `mosquitto_sub -t 'meter/+/image' -C 1 -F '%l' ` prints a length in the 20–100 KB range.
- [ ] **Step 5: Commit** `feat(firmware): publish camera image over MQTT`.

### Task 5: Synthetic scene generator

**Files:**
- Modify: `training/synth.py`
- Create: `training/detect_synth.py`
- Test: `training/test_detect_synth.py`
- Modify: `training/pyproject.toml` (add `pytest` to a `dev` group)

**Interfaces:**
- Produces in `synth.py`: `render_raw(rng, cls: int, neighbours: bool = True) -> tuple[np.ndarray, tuple[float, float, float, float]]` returning the augmented uint8 canvas (CH×CW) and the digit's tight box `(x, y, w, h)` in canvas pixels. `render()` is refactored to call it and its output stays unchanged for the same seed (existing classifier training must not shift).
- Produces: `compose_scene(rng, size: tuple[int, int] = (800, 600)) -> tuple[np.ndarray, list[tuple[float, float, float, float]]]`: grayscale scene with a bezel/background, one row of 4–8 digits (digits 0–9 via `render_raw(..., neighbours=False)`), random scale, perspective warp, noise, glare; boxes as normalised YOLO `(cx, cy, w, h)`.
- Produces: `write_yolo_dataset(out_dir: str, n: int, seed: int = 0, val_fraction: float = 0.1) -> str` writing `images/{train,val}`, `labels/{train,val}`, `data.yaml` (one class `digit`) and returning the yaml path.

- [ ] **Step 1: Write failing tests**: `test_render_unchanged_for_same_seed` (hash of `render(np.random.default_rng(0), 3)` before/after refactor, compute the expected hash before editing), `test_scene_boxes_in_bounds`, `test_scene_digit_count_range`, `test_boxes_cover_bright_or_dark_pixels` (mean abs difference between box interior and a ring outside it is above a threshold), `test_yolo_dataset_layout`.
- [ ] **Step 2: Run** `uv run pytest test_detect_synth.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Transform boxes through the same perspective matrix as the image, then take the axis-aligned bound.
- [ ] **Step 4: Preview**: `uv run python detect_synth.py --preview scenes.png` writes a 3×3 grid with boxes drawn; look at it and confirm boxes sit on digits. Add `training/scenes.png` to `.gitignore`.
- [ ] **Step 5: Run** tests. Expected: PASS. **Commit** `feat(training): synthetic meter scenes for detection`.

### Task 6: Detector training and export

**Files:**
- Create: `training/detect_train.py`
- Modify: `training/pyproject.toml` (optional group `detect` with `ultralytics`), `.gitignore` (`training/out/`, `data/detect/`, `server/models/*.onnx`)

**Interfaces:**
- Consumes: Task 5 `write_yolo_dataset`.
- Produces: CLI `uv run --group detect python detect_train.py [--n 4000] [--epochs 60] [--real DIR ...] [--out out/digits.onnx]`. Trains `yolov8n` from COCO weights, `imgsz=640`, one class; `--real` takes YOLO-format dataset folders to merge; exports ONNX opset 12, `simplify=True`, static shape. Prints val mAP50 on the synthetic val split and, when `--real` is given, on the real val split separately.

- [ ] **Step 1: Implement** the CLI. Merge real data by copying/symlinking into the training dataset with a `real_` filename prefix.
- [ ] **Step 2: Smoke run**: `uv run --group detect python detect_train.py --n 200 --epochs 1`. Expected: `out/digits.onnx` exists.
- [ ] **Step 3: Verify the export loads in the server detector**: from `server/backend`, `uv run python -c "from app.detect import Detector; Detector('../../training/out/digits.onnx').detect(__import__('numpy').zeros((600,800,3),'uint8'))"` returns a list without error. This pins the output layout `decode_yolo` assumes; if the shape differs, fix `decode_yolo` and its tests.
- [ ] **Step 4: Full run** `--n 4000 --epochs 60` (long, run in background). Record val mAP50 in the commit body.
- [ ] **Step 5: Commit** `feat(training): train and export digit detector`.

### Task 7: Zones tab UI

**Files:**
- Create: `server/frontend/src/routes/ZonesTab.svelte`, `server/frontend/src/lib/ZoneOverlay.svelte`, `server/frontend/src/lib/zones.js`, `server/frontend/src/lib/zones.test.js`
- Modify: `server/frontend/src/lib/api.js`, `server/frontend/src/routes/DevicePage.svelte`, `server/frontend/src/App.svelte`, `server/frontend/src/app.css`, `DESIGN.md`

**Interfaces:**
- Produces in `api.js`: `fetchZones(id) -> Promise<ZonesResponse>`, `redetectZones(id) -> Promise<ZonesResponse>` (POST), `imageUrl(id, ts) -> string` (`/api/devices/<id>/image?v=<ts>` so a new image busts the cache).
- Produces in `zones.js`: `confidenceLabel(conf: number) -> string` (`"97%"`), `labelAnchor(box, image) -> {x, y}` (number badge position: above the box top-left, clamped inside the image), `statusMessage(status: string) -> {title, body}` for `no_image`, `no_model`, `none_found`.
- Routing: `#/device/<id>` = Usage, `#/device/<id>/zones` = Zones. `App.svelte` parses the optional `/zones` suffix and passes `tab` to `DevicePage`; tab buttons are links (`<a>`), so back/forward and reload keep the tab.
- `ZoneOverlay.svelte` props: `{ image: {width, height, src}, boxes }`; renders `<img>` with an absolutely positioned SVG (`viewBox` = image size, `preserveAspectRatio` matching) so boxes scale with the photo.

- [ ] **Step 1: Write failing tests** in `zones.test.js`: `confidenceLabel(0.973) === "97%"`, `confidenceLabel(1) === "100%"`, `labelAnchor` clamps at image edges, `statusMessage` returns distinct title/body for each status and a fallback for unknown.
- [ ] **Step 2: Run** `npm test`. Expected: FAIL.
- [ ] **Step 3: Implement helpers and API functions.**
- [ ] **Step 4: Build the UI.** Tab bar uses the existing `.segments` style (Usage | Zones). Zones tab content, top to bottom: a plate holding the photo with overlay (boxes in `--vermilion` 2px hairline with an ink number badge, new CSS vars not needed), a caption line ("N digits found · detected <time> · model <name>"), a definition-style list of boxes (`1  97%`) in the ruled-list style, a "Re-detect" button (min 44px, ink border, disabled with "Detecting…" while pending), and for non-`ok` statuses a plate with `statusMessage`. Skeleton while loading, banner with Retry on error (reuse `.banner`). Poll with the existing `poll(load, 30000)`. Box numbers must not rely on color alone: badge text shows the index. Overlay `aria-label` and a visually hidden text list of boxes for screen readers. Fixes the stale-mix case: store `{zones}` as one object and derive image src from `zones.image.ts`.
- [ ] **Step 5: Update `DESIGN.md`** with the Zones components (overlay, badge, tab bar) in the Components section.
- [ ] **Step 6: Verify** `npm test` passes and `npm run build` succeeds. Visual check in the browser pane at 375px and desktop width, light and dark: use `uv run python scripts/fake_meter.py --devices 1 --image <test jpeg>` against the compose broker (or the e2e setup in Task 9). Take screenshots and look for overflow, overlap, and contrast problems.
- [ ] **Step 7: Commit** `feat(web): zones tab with detected digit boxes`.

### Task 8: Real data, deployment, docs

**Files:**
- Create: `training/import_coco.py`
- Modify: `README.md`, `server/docker-compose.yml`, `server/Dockerfile` (only if a system lib is missing), `CLAUDE.md`, `.gitignore`

**Interfaces:**
- Produces: `uv run python import_coco.py --images DIR --annotations FILE.json --out data/detect/yuva-eb [--category NAME]` converting COCO boxes to a YOLO one-class folder (`images/`, `labels/`, `data.yaml`).

- [ ] **Step 1: Check size before downloading.** Find the file links on https://data.mendeley.com/datasets/fnn44p4mj8/1, get sizes (HEAD request or page). Tell the user the filename, source and size and wait for a yes (user approved the dataset in principle, not a specific size). Download each into its own new empty directory under `data/detect/raw/`.
- [ ] **Step 2: Inspect annotations** (category names, box sizes vs image size). Decide: boxes are per digit → use. Boxes are per display or contain other classes → do not use for training; write the finding in `CLAUDE.md` and the final report, skip Steps 3–4's training part.
- [ ] **Step 3: Implement `import_coco.py`** with a test on a tiny fabricated COCO json (`training/test_import_coco.py`): boxes converted to normalised YOLO, only the chosen category kept.
- [ ] **Step 4: Attribution.** Add a "Dataset attribution" section to `README.md`: YUVA EB, Karthick K and Kavaskar S, Mendeley Data, DOI `10.17632/fnn44p4mj8.1`, CC0 1.0, changes made. Update the "Datasets in use" line in `CLAUDE.md`.
- [ ] **Step 5: Deployment.** `docker-compose.yml`: add `./models:/models:ro` volume, env `DETECTOR_MODEL: /models/digits.onnx`, `IMAGE_DIR: /data/images`. README Server section: where to put `digits.onnx`, how to train it, the `image` MQTT topic, zones tab, and the licence note (Ultralytics AGPL-3.0 used for training only). `docker compose build` must succeed.
- [ ] **Step 6: Commit** `feat: real-data import, deployment and docs for zone detection`.

### Task 9: End-to-end verification

- [ ] **Step 1:** Run the server locally (`uv run uvicorn app.main:app` with `DETECTOR_MODEL=../../training/out/digits.onnx`, a local Mosquitto from compose), publish a synthetic scene with `fake_meter.py --image`, open `#/device/<id>/zones` in the browser pane.
- [ ] **Step 2:** Confirm: photo shows, boxes sit on the digits in order, Re-detect works, removing the model env shows the `no_model` state, a corrupt payload to `meter/x/image` leaves the page unchanged. Screenshots at 375px light and dark.
- [ ] **Step 3:** Run `uv run pytest` (server, training) and `npm test`, `npm run build`. Report exact results, including anything not run (firmware compile, real-photo accuracy).
