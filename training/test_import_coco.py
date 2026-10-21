import json
import os

import cv2
import numpy as np

from import_coco import convert


def make_coco(tmp_path, n_images=10):
    images_dir = tmp_path / "raw"
    images_dir.mkdir()
    images, annotations = [], []
    for i in range(n_images):
        cv2.imwrite(str(images_dir / f"img{i}.jpg"), np.full((100, 200, 3), 90, np.uint8))
        images.append({"id": i, "file_name": f"img{i}.jpg", "width": 200, "height": 100})
        annotations.append({"id": 2 * i, "image_id": i, "category_id": 1, "bbox": [20, 10, 40, 80]})
        annotations.append({"id": 2 * i + 1, "image_id": i, "category_id": 2,
                            "bbox": [100, 10, 40, 80]})
    coco = {"images": images, "annotations": annotations,
            "categories": [{"id": 1, "name": "digit"}, {"id": 2, "name": "display"}]}
    path = tmp_path / "ann.json"
    path.write_text(json.dumps(coco))
    return str(images_dir), str(path)


def test_converts_boxes_to_normalised_yolo(tmp_path):
    images, ann = make_coco(tmp_path)
    out = tmp_path / "out"
    n = convert(images, ann, str(out), categories=["digit"], val_fraction=0.2)
    assert n == 10
    labels = list((out / "labels").rglob("*.txt"))
    assert len(labels) == 10
    line = labels[0].read_text().strip()
    assert line == "0 0.200000 0.500000 0.200000 0.800000"


def test_only_chosen_category_kept(tmp_path):
    images, ann = make_coco(tmp_path)
    out = tmp_path / "out"
    convert(images, ann, str(out), categories=["display"], val_fraction=0.2)
    line = next((out / "labels").rglob("*.txt")).read_text().strip()
    assert line == "0 0.600000 0.500000 0.200000 0.800000"


def test_split_sizes_and_yaml(tmp_path):
    images, ann = make_coco(tmp_path)
    out = tmp_path / "out"
    convert(images, ann, str(out), categories=["digit"], val_fraction=0.2)
    assert len(list((out / "images" / "val").iterdir())) == 2
    assert len(list((out / "images" / "train").iterdir())) == 8
    assert "digit" in (out / "data.yaml").read_text()


def test_images_without_boxes_are_skipped(tmp_path):
    images, ann = make_coco(tmp_path, n_images=4)
    data = json.loads(open(ann).read())
    data["annotations"] = [a for a in data["annotations"] if a["image_id"] != 0]
    open(ann, "w").write(json.dumps(data))
    assert convert(images, ann, str(tmp_path / "out"), categories=["digit"]) == 3


def test_images_written_gray_and_downscaled(tmp_path):
    images, ann = make_coco(tmp_path, n_images=2)
    out = tmp_path / "out"
    convert(images, ann, str(out), categories=["digit"], val_fraction=0.0, max_side=100)
    img = cv2.imread(str(next((out / "images" / "train").iterdir())), cv2.IMREAD_UNCHANGED)
    assert img.ndim == 2 and max(img.shape) == 100
    line = next((out / "labels").rglob("*.txt")).read_text().strip()
    assert line == "0 0.200000 0.500000 0.200000 0.800000"


def test_labelbox_url_names_map_to_numbered_files(tmp_path):
    images, ann = make_coco(tmp_path, n_images=2)
    data = json.loads(open(ann).read())
    for im in data["images"]:
        n = im["id"] + 1
        im["file_name"] = f"https://storage.example.com/bucket%2Fabc-{n}.jpg"
        os.rename(os.path.join(images, f"img{im['id']}.jpg"), os.path.join(images, f"{n}.JPG"))
    open(ann, "w").write(json.dumps(data))
    assert convert(images, ann, str(tmp_path / "out"), categories=["digit"]) == 2


def test_same_file_name_in_two_folders_is_rejected(tmp_path):
    import pytest
    images, ann = make_coco(tmp_path, n_images=1)
    other = os.path.join(images, "other")
    os.makedirs(other)
    cv2.imwrite(os.path.join(other, "img0.jpg"), np.full((100, 200, 3), 10, np.uint8))
    with pytest.raises(ValueError, match="more than one"):
        convert(images, ann, str(tmp_path / "out"), categories=["digit"])
