import json
from dataclasses import dataclass


@dataclass
class Detection:
    image: str
    label: str
    confidence: float
    x: float
    y: float
    w: float
    h: float


def load_detections(path):
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    if isinstance(raw, dict) and "detections" in raw:
        raw = raw["detections"]
    dets = []
    for d in raw:
        bbox = d["bbox"]
        dets.append(Detection(
            image=str(d.get("image", "")),
            label=str(d["label"]).strip().lower(),
            confidence=float(d.get("confidence", 1.0)),
            x=float(bbox[0]),
            y=float(bbox[1]),
            w=float(bbox[2]),
            h=float(bbox[3]),
        ))
    return dets


def pick_variant(label, w_px, h_px, variants):
    table = variants.get(label)
    if not table:
        raise KeyError(f"no size variants registered for component '{label}'")
    best = None
    best_d = None
    for v in table:
        d = (float(v["w_px"]) - w_px) ** 2 + (float(v["h_px"]) - h_px) ** 2
        if best_d is None or d < best_d:
            best_d = d
            best = v
    return best


def component_masses(detections, variants):
    groups = {}
    for det in detections:
        v = pick_variant(det.label, det.w, det.h, variants)
        key = (det.label, v["name"])
        g = groups.setdefault(key, {"label": det.label, "variant": v["name"], "count": 0, "unit_mass_g": float(v["mass_g"]), "total_g": 0.0})
        g["count"] += 1
        g["total_g"] += g["unit_mass_g"]
    return list(groups.values())
