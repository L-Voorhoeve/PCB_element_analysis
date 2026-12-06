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


def pick_variant(label, w_px, h_px, variants, mm_per_px=None):
    table = variants.get(label)
    if isinstance(table, dict):
        table = table.get("variants")
    if not table:
        raise KeyError(f"no size variants registered for component '{label}'")
    best = None
    best_d = None
    for v in table:
        if mm_per_px and v.get("w_mm") and v.get("h_mm"):
            d = (float(v["w_mm"]) - w_px * mm_per_px) ** 2 + (float(v["h_mm"]) - h_px * mm_per_px) ** 2
        else:
            d = (float(v["w_px"]) - w_px) ** 2 + (float(v["h_px"]) - h_px) ** 2
        if best_d is None or d < best_d:
            best_d = d
            best = v
    return best


def component_masses(detections, variants, mm_per_px=None):
    groups = {}
    for det in detections:
        entry = variants.get(det.label)
        if entry is None:
            raise KeyError(f"no size variants registered for component '{det.label}'")
        if isinstance(entry, dict) and entry.get("variants"):
            v = pick_variant(det.label, det.w, det.h, variants, mm_per_px=mm_per_px)
            vname = v["name"]
            unit = float(v["mass_g"])
        elif isinstance(entry, dict) and entry.get("typical_mass_g") is not None:
            vname = "typical"
            unit = float(entry["typical_mass_g"])
        elif isinstance(entry, list):
            v = pick_variant(det.label, det.w, det.h, variants, mm_per_px=mm_per_px)
            vname = v["name"]
            unit = float(v["mass_g"])
        else:
            raise KeyError(f"no mass information for component '{det.label}'")
        key = (det.label, vname)
        g = groups.setdefault(key, {"label": det.label, "variant": vname, "count": 0, "unit_mass_g": unit, "total_g": 0.0})
        g["count"] += 1
        g["total_g"] += unit
    return list(groups.values())
