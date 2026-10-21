"""Convert a COCO-format detection dataset to a one-class YOLO folder for detect_train.py.

Usage:
    uv run python import_coco.py --images data/detect/raw/images --annotations export.json \
        --out data/detect/yuva-eb --category digit

Every kept box becomes class 0 (`digit`). Images with no kept boxes are skipped. Add the dataset
to the attribution list in README.md before using it (see CLAUDE.md).
"""
import argparse
import json
import os
import re

import cv2
import numpy as np


def _index_images(root: str) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for dirpath, _, names in os.walk(root):
        for name in names:
            found.setdefault(name.lower(), []).append(os.path.join(dirpath, name))
    return found


def _resolve(file_name: str, files: dict[str, list[str]]) -> str | None:
    """Find the image file for a COCO `file_name`. Labelbox exports name images by URL, ending in
    `-<n>.jpg`; those match a raw photo named `<n>.<ext>`. A name that matches files in more than
    one folder is an error, since the wrong photo could be paired with the labels."""
    base = os.path.basename(file_name).lower()
    found = files.get(base)
    if not found:
        m = re.search(r"-(\d+)\.\w+$", file_name)
        found = [p for n, ps in files.items() if m and os.path.splitext(n)[0] == m.group(1)
                 for p in ps]
    if len(found) > 1:
        raise ValueError(f"{file_name} matches more than one file: {', '.join(found)}")
    return found[0] if found else None


def convert(images_dir: str, annotations: str, out_dir: str, categories: list[str] | None = None,
            val_fraction: float = 0.15, seed: int = 0, max_side: int | None = 1280) -> int:
    """Write the YOLO dataset and return how many images were kept.

    Images are written as grayscale JPEG (the device sends grayscale) with the longer side at most
    `max_side`. Boxes are normalised, so the downscale does not touch the labels.
    """
    with open(annotations) as f:
        coco = json.load(f)
    wanted = {c["id"] for c in coco["categories"] if categories is None or c["name"] in categories}
    boxes: dict[int, list] = {}
    for a in coco["annotations"]:
        if a["category_id"] in wanted:
            boxes.setdefault(a["image_id"], []).append(a["bbox"])

    files = _index_images(images_dir)
    paths = {im["id"]: _resolve(im["file_name"], files) for im in coco["images"]}
    kept = [im for im in coco["images"] if im["id"] in boxes and paths[im["id"]]]
    order = np.random.default_rng(seed).permutation(len(kept))
    n_val = round(len(kept) * val_fraction)
    val_ids = {kept[i]["id"] for i in order[:n_val]}

    for split in ("train", "val"):
        os.makedirs(os.path.join(out_dir, "images", split), exist_ok=True)
        os.makedirs(os.path.join(out_dir, "labels", split), exist_ok=True)
    for im in kept:
        split = "val" if im["id"] in val_ids else "train"
        stem = os.path.splitext(os.path.basename(paths[im["id"]]))[0]
        img = cv2.imread(paths[im["id"]], cv2.IMREAD_GRAYSCALE)
        if img is None:
            raise ValueError(f"cannot read {paths[im['id']]}")
        if max_side and max(img.shape) > max_side:
            k = max_side / max(img.shape)
            img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        cv2.imwrite(os.path.join(out_dir, "images", split, stem + ".jpg"), img,
                    [cv2.IMWRITE_JPEG_QUALITY, 92])
        w, h = im["width"], im["height"]
        with open(os.path.join(out_dir, "labels", split, stem + ".txt"), "w") as f:
            for x, y, bw, bh in boxes[im["id"]]:
                f.write(f"0 {(x + bw / 2) / w:.6f} {(y + bh / 2) / h:.6f} "
                        f"{bw / w:.6f} {bh / h:.6f}\n")
    with open(os.path.join(out_dir, "data.yaml"), "w") as f:
        f.write(f"path: {os.path.abspath(out_dir).replace(os.sep, '/')}\n"
                "train: images/train\nval: images/val\nnames:\n  0: digit\n")
    return len(kept)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", required=True)
    ap.add_argument("--annotations", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--category", nargs="*", help="COCO category names to keep (default all)")
    ap.add_argument("--val-fraction", type=float, default=0.15)
    args = ap.parse_args()
    n = convert(args.images, args.annotations, args.out, args.category, args.val_fraction)
    print(f"kept {n} images in {args.out}")


if __name__ == "__main__":
    main()
