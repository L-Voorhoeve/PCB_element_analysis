import json
import os

import numpy as np
import pytest

from pcb_crm.live import load_class_map
from pcb_crm.segment import load_box_annotations, masks_to_yolo_seg, mask_to_polygon

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_load_box_annotations_list_and_coco(tmp_path):
    p = tmp_path / "boxes.json"
    p.write_text(json.dumps([
        {"image": "a.jpg", "class_name": "Ceramic Capacitor", "bbox": [10, 20, 50, 60]},
        {"image": "a.jpg", "label": "IC", "bbox": [1, 2, 3, 4]},
    ]))
    boxes = load_box_annotations(str(p))
    assert boxes[0]["bbox"] == [10.0, 20.0, 50.0, 60.0]
    assert boxes[1]["class_name"] == "IC"
    p2 = tmp_path / "coco.json"
    p2.write_text(json.dumps({"annotations": [{"image": "b.jpg", "class_name": "MOSFET", "bbox": [0, 0, 5, 5]}]}))
    assert load_box_annotations(str(p2))[0]["image"] == "b.jpg"


def test_masks_to_yolo_seg_uses_mapped_class():
    cmap = load_class_map()
    class_names = ["ic", "mlcc", "oscillator"]
    mask = np.zeros((100, 200), dtype=bool)
    mask[10:30, 20:60] = True
    seg = [{"class_name": "Ceramic Capacitor", "bbox": [20, 10, 60, 30], "mask": mask}]
    lines = masks_to_yolo_seg(seg, 200, 100, class_names, cmap)
    assert lines[0].startswith("1 ")
    pts = lines[0].split()[1:]
    assert all(0.0 <= float(v) <= 1.0 for v in pts)


def test_mask_to_polygon_fallback_bbox():
    mask = np.zeros((50, 50), dtype=bool)
    mask[5:15, 7:21] = True
    poly = mask_to_polygon(mask)
    assert len(poly) >= 3
    xs = [p[0] for p in poly]
    assert min(xs) == 7 and max(xs) == 20
