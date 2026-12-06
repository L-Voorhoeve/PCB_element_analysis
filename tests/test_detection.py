import pytest

from pcb_crm.detection import Detection, component_masses, load_detections, pick_variant

VARIANTS = {
    "resistor": [
        {"name": "0402", "w_px": 20, "h_px": 10, "mass_g": 0.001},
        {"name": "0805", "w_px": 40, "h_px": 20, "mass_g": 0.008},
    ]
}


def test_bbox_picks_variant_only():
    v = pick_variant("resistor", 41, 21, VARIANTS)
    assert v["name"] == "0805"
    v = pick_variant("resistor", 19, 9, VARIANTS)
    assert v["name"] == "0402"


def test_mass_is_count_times_weighed_variant_mass_not_bbox_scaled():
    dets = [
        Detection("a.jpg", "resistor", 0.9, 0, 0, 40, 20),
        Detection("a.jpg", "resistor", 0.9, 0, 0, 42, 22),
        Detection("a.jpg", "resistor", 0.9, 0, 0, 20, 10),
    ]
    groups = component_masses(dets, VARIANTS)
    by_variant = {g["variant"]: g for g in groups}
    assert by_variant["0805"]["count"] == 2
    assert by_variant["0805"]["total_g"] == pytest.approx(2 * 0.008)
    assert by_variant["0402"]["total_g"] == pytest.approx(0.001)


def test_unknown_label_raises():
    with pytest.raises(KeyError):
        pick_variant("led", 5, 5, VARIANTS)


def test_mm_per_px_uses_real_package_dimensions():
    from pcb_crm.pipeline import load_variants
    variants = load_variants()
    mm_per_px = 0.05
    v = pick_variant("mlcc", 32, 16, variants, mm_per_px=mm_per_px)
    assert v["name"] == "0603"
    assert v["w_mm"] == pytest.approx(1.6)
    v = pick_variant("mlcc", 20, 10, variants, mm_per_px=mm_per_px)
    assert v["name"] == "0402"


def test_load_detections_json(tmp_path):
    p = tmp_path / "dets.json"
    p.write_text('{"detections": [{"image": "i.jpg", "label": "Resistor", "confidence": 0.5, "bbox": [1, 2, 40, 20]}]}')
    dets = load_detections(str(p))
    assert dets[0].label == "resistor"
    assert dets[0].w == 40 and dets[0].h == 20
