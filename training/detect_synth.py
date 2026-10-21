"""Synthetic meter scenes with digit boxes, for training the zone detector.

Usage:
    uv run python detect_synth.py --preview scenes.png          # look at samples with boxes
    uv run python detect_synth.py --out data/detect/synth --n 4000
"""
import argparse
import os

import cv2
import numpy as np

from synth import augment, render_raw

SCENE_W, SCENE_H = 800, 600


def _tile(rng, cls, lcd):
    """Render one digit of the wanted display style and crop it to its cell."""
    while True:
        seed = int(rng.integers(2**31))
        if (np.random.default_rng(seed).random() < 0.5) == lcd:
            break
    canvas, (x, y, w, h) = render_raw(np.random.default_rng(seed), cls, neighbours=False)
    x0, y0 = max(int(round(x)), 0), max(int(round(y)), 0)
    x1, y1 = min(int(round(x + w)), canvas.shape[1]), min(int(round(y + h)), canvas.shape[0])
    return canvas[y0:y1, x0:x1].astype(np.float32)


def _background(rng):
    base = rng.uniform(20, 200)
    gx, gy = np.meshgrid(np.linspace(-1, 1, SCENE_W), np.linspace(-1, 1, SCENE_H))
    img = base + 30 * (rng.uniform(-1, 1) * gx + rng.uniform(-1, 1) * gy)
    img += cv2.GaussianBlur(rng.normal(0, 25, img.shape).astype(np.float32), (0, 0), 6)
    return img.astype(np.float32)


def _perspective(rng, img, boxes):
    """Warp the scene and the box corners with the same random perspective."""
    h, w = img.shape
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    jitter = rng.uniform(-0.05, 0.05, (4, 2)) * np.float32([w, h])
    dst = (src + jitter).astype(np.float32)
    m = cv2.getPerspectiveTransform(src, dst)
    img = cv2.warpPerspective(img, m, (w, h), borderMode=cv2.BORDER_REPLICATE)
    return img, [_move(b, lambda p: cv2.perspectiveTransform(p[None], m)[0]) for b in boxes]


def _move(box, fn):
    """Apply a point mapping to a box's corners and return the enclosing axis-aligned box."""
    x, y, w, h = box
    pts = fn(np.float32([[x, y], [x + w, y], [x + w, y + h], [x, y + h]]))
    x0, y0 = pts.min(axis=0)
    x1, y1 = pts.max(axis=0)
    return float(x0), float(y0), float(x1 - x0), float(y1 - y0)


def _build(rng):
    n = int(rng.integers(4, 9))
    lcd = rng.random() < 0.5
    bg = _background(rng)

    # Row geometry: digits share one height; the whole row fits within 70% of the width.
    height = float(rng.uniform(45, 85))
    tiles = [_tile(rng, int(rng.integers(10)), lcd) for _ in range(n)]
    widths = [height * t.shape[1] / t.shape[0] * rng.uniform(0.9, 1.1) for t in tiles]
    gap = [w * rng.uniform(0.25, 0.6) for w in widths]
    total = sum(widths) + sum(gap[:-1])
    if total > 0.7 * SCENE_W:
        s = 0.7 * SCENE_W / total
        height, widths, gap = height * s, [w * s for w in widths], [g * s for g in gap]
        total = 0.7 * SCENE_W
    left = (SCENE_W - total) / 2 + rng.normal(0, SCENE_W * 0.02)
    top = (SCENE_H - height) / 2 + rng.normal(0, SCENE_H * 0.04)

    # Display panel behind the row.
    pad_x, pad_y = rng.uniform(0.15, 0.4) * height, rng.uniform(0.25, 0.5) * height
    ref = tiles[0]
    panel_level = float(np.median(np.concatenate([ref[0], ref[-1]])))
    scene = bg
    p0 = (int(left - pad_x), int(top - pad_y))
    p1 = (int(left + total + pad_x), int(top + height + pad_y))
    cv2.rectangle(scene, p0, p1, float(panel_level), -1)
    cv2.rectangle(scene, p0, p1, float(np.clip(panel_level + rng.choice([-60, 60]), 0, 255)),
                  int(rng.integers(1, 4)))

    boxes = []
    x = left
    for tile, w, g in zip(tiles, widths, gap + [0]):
        wi, hi = max(int(round(w)), 2), max(int(round(height)), 2)
        resized = cv2.resize(tile, (wi, hi), interpolation=cv2.INTER_AREA)
        # Match the tile's own background level to the panel.
        tile_bg = float(np.median(np.concatenate([tile[0], tile[-1]])))
        resized = resized + (panel_level - tile_bg)
        xi, yi = int(round(x)), int(round(top))
        scene[yi:yi + hi, xi:xi + wi] = np.clip(resized, 0, 255)
        boxes.append((float(xi), float(yi), float(wi), float(hi)))
        x += w + g

    scene, boxes = _perspective(rng, np.clip(scene, 0, 255).astype(np.uint8), boxes)
    scene, m = augment(rng, scene, return_matrix=True)
    boxes = [_move(b, lambda p: p @ m[:, :2].T + m[:, 2]) for b in boxes]
    return scene, boxes


def compose_scene(rng, size=(SCENE_W, SCENE_H)):
    """Return a grayscale scene and its digit boxes as normalised (cx, cy, w, h), left to right."""
    assert tuple(size) == (SCENE_W, SCENE_H)
    while True:
        scene, boxes = _build(rng)
        out = []
        for x, y, w, h in boxes:
            cx0, cy0 = max(x, 0), max(y, 0)
            cx1, cy1 = min(x + w, SCENE_W), min(y + h, SCENE_H)
            if cx1 <= cx0 or cy1 <= cy0 or (cx1 - cx0) * (cy1 - cy0) < 0.9 * w * h:
                continue
            out.append(((cx0 + cx1) / 2 / SCENE_W, (cy0 + cy1) / 2 / SCENE_H,
                        (cx1 - cx0) / SCENE_W, (cy1 - cy0) / SCENE_H))
        if len(out) >= 4:
            return scene, sorted(out)


def write_yolo_dataset(out_dir: str, n: int, seed: int = 0, val_fraction: float = 0.1) -> str:
    """Write `n` scenes as a YOLO dataset and return the path of its data.yaml."""
    rng = np.random.default_rng(seed)
    n_val = round(n * val_fraction)
    for split, count in (("train", n - n_val), ("val", n_val)):
        os.makedirs(os.path.join(out_dir, "images", split), exist_ok=True)
        os.makedirs(os.path.join(out_dir, "labels", split), exist_ok=True)
        for i in range(count):
            scene, boxes = compose_scene(rng)
            name = f"synth_{split}_{i:05d}"
            cv2.imwrite(os.path.join(out_dir, "images", split, name + ".jpg"), scene,
                        [cv2.IMWRITE_JPEG_QUALITY, 90])
            with open(os.path.join(out_dir, "labels", split, name + ".txt"), "w") as f:
                for cx, cy, w, h in boxes:
                    f.write(f"0 {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}\n")
    yaml_path = os.path.join(out_dir, "data.yaml")
    with open(yaml_path, "w") as f:
        f.write(f"path: {os.path.abspath(out_dir).replace(os.sep, '/')}\n"
                "train: images/train\nval: images/val\nnames:\n  0: digit\n")
    return yaml_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", help="write a 3x3 grid of scenes with boxes drawn")
    ap.add_argument("--out", help="write a YOLO dataset here")
    ap.add_argument("--n", type=int, default=4000)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    if args.preview:
        rng = np.random.default_rng(args.seed)
        tiles = []
        for _ in range(9):
            scene, boxes = compose_scene(rng)
            vis = cv2.cvtColor(scene, cv2.COLOR_GRAY2BGR)
            for cx, cy, w, h in boxes:
                p0 = (int((cx - w / 2) * SCENE_W), int((cy - h / 2) * SCENE_H))
                p1 = (int((cx + w / 2) * SCENE_W), int((cy + h / 2) * SCENE_H))
                cv2.rectangle(vis, p0, p1, (0, 0, 255), 2)
            tiles.append(cv2.resize(vis, None, fx=0.5, fy=0.5))
        rows = [np.hstack(tiles[i:i + 3]) for i in range(0, 9, 3)]
        cv2.imwrite(args.preview, np.vstack(rows))
        print(f"wrote {args.preview}")
    if args.out:
        print(write_yolo_dataset(args.out, args.n, args.seed))


if __name__ == "__main__":
    main()
