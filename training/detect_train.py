"""Train the digit zone detector and export it to ONNX for the server.

Usage:
    uv run --group detect python detect_train.py                      # synthetic scenes only
    uv run --group detect python detect_train.py --real data/detect/yuva-eb
    uv run --group detect python detect_train.py --n 200 --epochs 1   # smoke run

`--real` takes YOLO-format folders (images/, labels/, data.yaml) made by import_coco.py. Every
dataset used must have an attribution entry in README.md (see CLAUDE.md).

Ultralytics is AGPL-3.0 and is used for training only; the server runs the ONNX file with
onnxruntime.
"""
import argparse
import os
import shutil
import tempfile

from detect_synth import write_yolo_dataset


def merge_real(dataset_dir: str, real_dirs: list[str], repeat: int = 1) -> None:
    """Copy real YOLO datasets into the training set. Their val images stay in a separate
    `val_real` split so their accuracy is reported on its own. Train images are repeated `repeat`
    times so a small real set is not drowned by the synthetic scenes."""
    for src in real_dirs:
        tag = os.path.basename(os.path.normpath(src))
        for split, dest in (("train", "train"), ("val", "val_real")):
            img_src = os.path.join(src, "images", split)
            if not os.path.isdir(img_src):
                continue
            for sub in ("images", "labels"):
                os.makedirs(os.path.join(dataset_dir, sub, dest), exist_ok=True)
            for name in os.listdir(img_src):
                stem = os.path.splitext(name)[0]
                label = os.path.join(src, "labels", split, stem + ".txt")
                for k in range(repeat if split == "train" else 1):
                    out = f"real_{tag}_{k}_{stem}"
                    shutil.copy(os.path.join(img_src, name),
                                os.path.join(dataset_dir, "images", dest, out + ".jpg"))
                    if os.path.isfile(label):
                        shutil.copy(label, os.path.join(dataset_dir, "labels", dest, out + ".txt"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=4000, help="synthetic scenes")
    ap.add_argument("--epochs", type=int, default=60)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--real", nargs="*", default=[], help="YOLO-format real dataset folders")
    ap.add_argument("--real-repeat", type=int, default=5,
                    help="times each real train image is repeated")
    ap.add_argument("--out", default="out/digits.onnx")
    ap.add_argument("--work", default="out/detect_work")
    ap.add_argument("--device", default="cpu")
    args = ap.parse_args()

    from ultralytics import YOLO

    shutil.rmtree(args.work, ignore_errors=True)
    yaml_path = write_yolo_dataset(args.work, args.n)
    if args.real:
        merge_real(args.work, args.real, args.real_repeat)

    model = YOLO("yolov8n.pt")
    model.train(data=yaml_path, epochs=args.epochs, imgsz=args.imgsz, device=args.device,
                project=os.path.abspath(os.path.join(args.work, "runs")), name="digits", exist_ok=True,
                batch=16, workers=2, plots=False, verbose=False)
    best = YOLO(os.path.join(os.path.abspath(args.work), "runs", "digits", "weights", "best.pt"))
    synth = best.val(data=yaml_path, imgsz=args.imgsz, device=args.device, plots=False)
    print(f"synthetic val mAP50: {synth.box.map50:.3f}")
    if args.real and os.path.isdir(os.path.join(args.work, "images", "val_real")):
        real_yaml = os.path.join(args.work, "data_real.yaml")
        with open(real_yaml, "w") as f:
            f.write(f"path: {os.path.abspath(args.work).replace(os.sep, '/')}\n"
                    "train: images/train\nval: images/val_real\nnames:\n  0: digit\n")
        real = best.val(data=real_yaml, imgsz=args.imgsz, device=args.device, plots=False)
        print(f"real val mAP50: {real.box.map50:.3f}")

    exported = best.export(format="onnx", imgsz=args.imgsz, opset=12, simplify=True,
                           dynamic=False)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    shutil.copy(exported, args.out)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
