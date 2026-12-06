import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from import_sem_edx import clean_sem_edx

LITERATURE = pd.DataFrame([
    {"component": "resistor", "element": "Sn", "wt_pct": 40.0, "spec": "bulk", "source": "datasheet SAC305 terminations"},
    {"component": "resistor", "element": "Cu", "wt_pct": 30.0, "spec": "bulk", "source": "datasheet"},
    {"component": "resistor", "element": "Ni", "wt_pct": 20.0, "spec": "bulk", "source": "datasheet"},
    {"component": "resistor", "element": "Ag", "wt_pct": 10.0, "spec": "bulk", "source": "datasheet"},
    {"component": "mlcc", "element": "Pd", "wt_pct": 30.0, "spec": "bulk", "source": "datasheet X7R"},
    {"component": "mlcc", "element": "Ag", "wt_pct": 30.0, "spec": "bulk", "source": "datasheet X7R"},
    {"component": "mlcc", "element": "Ni", "wt_pct": 25.0, "spec": "bulk", "source": "datasheet X7R"},
    {"component": "mlcc", "element": "Sn", "wt_pct": 15.0, "spec": "bulk", "source": "datasheet X7R"},
    {"component": "ic", "element": "Au", "wt_pct": 2.0, "spec": "surface", "source": "wire bonds"},
    {"component": "ic", "element": "Cu", "wt_pct": 55.0, "spec": "interior", "source": "leadframe"},
    {"component": "ic", "element": "Sn", "wt_pct": 38.0, "spec": "surface", "source": "plating"},
    {"component": "ic", "element": "Fe", "wt_pct": 5.0, "spec": "interior", "source": "leadframe alloy"},
    {"component": "connector", "element": "Cu", "wt_pct": 60.0, "spec": "interior", "source": "contacts"},
    {"component": "connector", "element": "Sn", "wt_pct": 25.0, "spec": "surface", "source": "plating"},
    {"component": "connector", "element": "Ni", "wt_pct": 15.0, "spec": "interior", "source": "barrier layer"},
    {"component": "oscillator", "element": "Si", "wt_pct": 46.7, "spec": "bulk", "source": "quartz crystal SiO2"},
    {"component": "oscillator", "element": "O", "wt_pct": 53.3, "spec": "bulk", "source": "quartz crystal SiO2"},
], columns=["component", "element", "wt_pct", "spec", "source"])

def main(out_path):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    data_dir = os.path.dirname(out_path)
    source = os.path.join(data_dir, "Element_analysis_PCB-components.xlsx")
    experimental = clean_sem_edx(source)
    lit_csv = os.path.join(data_dir, "literature_composition.csv")
    literature = LITERATURE
    if os.path.exists(lit_csv):
        extra = pd.read_csv(lit_csv)
        for col in ["url", "year", "method", "confidence"]:
            if col not in LITERATURE.columns:
                LITERATURE[col] = ""
        literature = pd.concat([LITERATURE, extra], ignore_index=True)
    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        literature.to_excel(writer, sheet_name="literature", index=False)
        experimental.to_excel(writer, sheet_name="experimental", index=False)
    print(f"wrote {out_path} ({len(literature)} literature rows, {len(experimental)} SEM-EDX rows in experimental sheet)")


if __name__ == "__main__":
    main(os.path.join(os.path.dirname(__file__), "..", "data", "components.xlsx"))
