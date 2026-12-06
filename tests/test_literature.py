import json
import os

import pandas as pd
import pytest

from pcb_crm import composition, pipeline

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_literature_csv_is_traceable():
    csv_path = os.path.join(ROOT, "data", "literature_composition.csv")
    df = pd.read_csv(csv_path)
    for col in ["component", "element", "wt_pct", "spec", "source", "url", "year", "method", "confidence"]:
        assert col in df.columns
    assert len(df) > 30
    assert df["url"].str.startswith("http").all()
    assert df["source"].str.len().gt(0).all()


def test_future_class_list_and_mapping_cover_all_classes():
    import openpyxl
    wb = openpyxl.load_workbook(os.path.join(ROOT, "data", "Element_analysis_PCB-components.xlsx"))
    classes = [str(r[0]).strip().lower() for r in wb["Component_classes(future)"].iter_rows(values_only=True) if r[0]]
    cmap = json.load(open(os.path.join(ROOT, "pcb_crm", "data", "class_map.json")))["map"]
    variants = pipeline.load_variants()
    missing_map = [c for c in classes if c not in cmap and not c.endswith("components")]
    assert missing_map == []
    for label in set(cmap.values()):
        assert label in variants, label


def test_composition_rows_provenance_and_sem_edx_override():
    out = composition.load_composition(os.path.join(ROOT, "data", "components.xlsx"))
    assert "rows" in out
    assert len(out["rows"]) > 0
    sem = [r for r in out["rows"] if "SEM-EDX" in str(r.get("source", ""))]
    lit = [r for r in out["rows"] if r not in sem]
    assert sem and lit
    assert out["composition"]["mlcc"]["Ni"] == pytest.approx(19.833333, rel=1e-3)
