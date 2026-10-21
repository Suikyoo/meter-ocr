import os

import cv2
import numpy as np

from detect_train import merge_real


def make_real(tmp_path):
    src = tmp_path / "real-set"
    for split, n in (("train", 2), ("val", 1)):
        (src / "images" / split).mkdir(parents=True)
        (src / "labels" / split).mkdir(parents=True)
        for i in range(n):
            cv2.imwrite(str(src / "images" / split / f"{split}{i}.jpg"), np.zeros((8, 8), np.uint8))
            (src / "labels" / split / f"{split}{i}.txt").write_text("0 0.5 0.5 0.2 0.2\n")
    return str(src)


def test_train_repeated_val_separate(tmp_path):
    work = tmp_path / "work"
    merge_real(str(work), [make_real(tmp_path)], repeat=3)
    assert len(os.listdir(work / "images" / "train")) == 6
    assert len(os.listdir(work / "labels" / "train")) == 6
    assert len(os.listdir(work / "images" / "val_real")) == 1
    assert not (work / "images" / "val").exists()
