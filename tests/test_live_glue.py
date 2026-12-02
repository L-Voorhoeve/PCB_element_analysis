import os

import pytest

from pcb_crm import pipeline
from pcb_crm.detection import Detection, component_masses
from pcb_crm.live import load_class_map, map_class_name, predictions_to_detections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_class_map_normalizes_model_names():
    cmap = load_class_map()
    assert map_class_name("Ceramic Capacitor", cmap) == "mlcc"
    assert map_class_name("MLCC", cmap) == "mlcc"
    assert map_class_name("IC", cmap) == "ic"
    assert map_class_name("MOSFET", cmap) == "ic"
    assert map_class_name("transistor", cmap) == "ic"
    assert map_class_name("crystal", cmap) == "oscillator"
    assert map_class_name("THD Capacitor", cmap) == "aluminium_film_capacitor"
    assert map_class_name("Aluminium Film Capacitor", cmap) == "aluminium_film_capacitor"
    assert map_class_name("Resistor", cmap) == "resistor"


def test_every_mapped_label_has_mass_and_composition():
    import os
    from pcb_crm import composition
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cmap = load_class_map()
    variants = pipeline.load_variants()
    comp = composition.load_composition(os.path.join(root, "data", "components.xlsx"))["composition"]
    for model_name, label in cmap.items():
        entry = variants[label]
        assert ("variants" in entry) or ("typical_mass_g" in entry), label
        assert label in comp, label


def test_predictions_to_detections_xyxy_to_xywh():
    cmap = load_class_map()
    preds = [{"class_name": "MLCC", "bbox": [10, 20, 50, 60], "confidence": 0.9}]
    dets = predictions_to_detections(preds, "frame.jpg", cmap)
    assert dets[0].label == "mlcc"
    assert (dets[0].x, dets[0].y, dets[0].w, dets[0].h) == (10.0, 20.0, 40.0, 40.0)


def test_typical_mass_fallback_when_no_variants():
    variants = {"tantalum_capacitor": {"typical_mass_g": 0.08}}
    dets = [Detection("f.jpg", "tantalum_capacitor", 0.9, 0, 0, 30, 30)]
    groups = component_masses(dets, variants)
    assert groups[0]["variant"] == "typical"
    assert groups[0]["total_g"] == pytest.approx(0.08)


def test_bbox_variant_still_preferred_when_variants_exist():
    variants = pipeline.load_variants()
    dets = [Detection("f.jpg", "resistor", 0.9, 0, 0, 41, 21)]
    groups = component_masses(dets, variants)
    assert groups[0]["variant"] == "0805"
    assert groups[0]["unit_mass_g"] == pytest.approx(0.008)


def test_assess_with_synthetic_sahi_style_predictions():
    cmap = load_class_map()
    variants = pipeline.load_variants()
    from pcb_crm import composition
    comp = composition.load_composition(os.path.join(ROOT, "data", "components.xlsx"))
    preds = [
        {"class_name": "Resistor", "bbox": [0, 0, 40, 20], "confidence": 0.9},
        {"class_name": "MLCC", "bbox": [100, 0, 132, 16], "confidence": 0.8},
    ]
    dets = predictions_to_detections(preds, "frame.jpg", cmap)
    comp_norm = composition.load_composition(os.path.join(ROOT, "data", "components.xlsx"), normalize=True)
    results = pipeline.assess(dets, comp_norm["composition"], variants, normalize=True)
    assert results["totals"]["mass_g"] == pytest.approx(0.008 + 0.0045, rel=1e-6)
    assert results["totals"]["crm_g"] > 0
    assert "Ni" in results["elements"]
