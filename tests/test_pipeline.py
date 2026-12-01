import json
import os

import pytest

from pcb_crm.pipeline import run


def test_end_to_end(tmp_path):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = run(
        detections_path=os.path.join(root, "examples", "detections.json"),
        components_xlsx=os.path.join(root, "data", "components.xlsx"),
        out_dir=str(tmp_path / "out"),
        normalize=False,
    )
    results = out["results"]
    assert os.path.exists(out["report_html"])
    assert os.path.exists(out["results_json"])
    assert results["totals"]["mass_g"] > 0
    assert results["totals"]["crm_g"] > 0
    assert results["totals"]["srm_g"] > 0
    assert results["totals"]["value_usd"] > 0
    assert results["totals"]["co2e_kg"] > 0
    with open(out["report_html"], encoding="utf-8") as f:
        doc = f.read()
    assert "Periodic table" in doc
    for el in ["Cu", "Sn", "Ag", "Pd", "Au", "Ni"]:
        assert f'<div class="sym">{el}' in doc


def test_missing_composition_raises(tmp_path):
    det = tmp_path / "d.json"
    det.write_text(json.dumps([{"image": "x", "label": "led", "confidence": 1.0, "bbox": [0, 0, 5, 5]}]))
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with pytest.raises(KeyError):
        run(str(det), os.path.join(root, "data", "components.xlsx"), str(tmp_path / "o"))
