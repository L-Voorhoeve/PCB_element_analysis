import pandas as pd
import pytest

from pcb_crm.composition import element_masses_kg, load_composition


def _write(tmp_path, literature, experimental=None):
    p = tmp_path / "components.xlsx"
    with pd.ExcelWriter(p, engine="openpyxl") as w:
        pd.DataFrame(literature).to_excel(w, sheet_name="literature", index=False)
        if experimental is not None:
            pd.DataFrame(experimental).to_excel(w, sheet_name="experimental", index=False)
    return str(p)


LIT = [
    {"component": "resistor", "element": "Sn", "wt_pct": 40.0, "spec": "bulk", "source": "lit"},
    {"component": "resistor", "element": "Cu", "wt_pct": 60.0, "spec": "bulk", "source": "lit"},
    {"component": "ic", "element": "Au", "wt_pct": 2.0, "spec": "surface", "source": "lit"},
    {"component": "ic", "element": "Cu", "wt_pct": 98.0, "spec": "interior", "source": "lit"},
]
EXP = [
    {"component": "resistor", "element": "Sn", "wt_pct": 50.0, "spec": "interior", "source": "lab"},
    {"component": "resistor", "element": "Sn", "wt_pct": 30.0, "spec": "surface", "source": "lab"},
]


def test_experimental_overrides_literature(tmp_path):
    path = _write(tmp_path, LIT, EXP)
    out = load_composition(path)
    comp = out["composition"]["resistor"]
    assert comp["Sn"] == pytest.approx(50.0)
    assert comp["Cu"] == pytest.approx(60.0)


def test_interior_preferred_over_other_specs(tmp_path):
    path = _write(tmp_path, LIT, EXP)
    out = load_composition(path)
    assert out["composition"]["resistor"]["Sn"] == pytest.approx(50.0)


def test_spec_rows_averaged_when_no_interior(tmp_path):
    lit = [
        {"component": "mlcc", "element": "Pd", "wt_pct": 30.0, "spec": "surface", "source": "a"},
        {"component": "mlcc", "element": "Pd", "wt_pct": 40.0, "spec": "bulk", "source": "b"},
    ]
    path = _write(tmp_path, lit)
    out = load_composition(path)
    assert out["composition"]["mlcc"]["Pd"] == pytest.approx(35.0)


def test_normalize_to_100_wt(tmp_path):
    path = _write(tmp_path, LIT)
    out = load_composition(path, normalize=True)
    total = sum(out["composition"]["resistor"].values())
    assert total == pytest.approx(100.0)


def test_element_masses_kg():
    em = element_masses_kg(2.0, {"Cu": 50.0, "Sn": 50.0})
    assert em["Cu"] == pytest.approx(0.001)
    assert em["Sn"] == pytest.approx(0.001)
