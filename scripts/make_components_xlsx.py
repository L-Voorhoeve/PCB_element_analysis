import os

import pandas as pd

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
], columns=["component", "element", "wt_pct", "spec", "source"])

EXPERIMENTAL = pd.DataFrame([
    {"component": "resistor", "element": "Sn", "wt_pct": 42.0, "spec": "interior", "source": "lab XRF batch 7"},
    {"component": "resistor", "element": "Sn", "wt_pct": 35.0, "spec": "surface", "source": "lab XRF batch 7"},
    {"component": "resistor", "element": "Cu", "wt_pct": 28.0, "spec": "interior", "source": "lab XRF batch 7"},
    {"component": "resistor", "element": "Ni", "wt_pct": 20.0, "spec": "interior", "source": "lab XRF batch 7"},
    {"component": "resistor", "element": "Ag", "wt_pct": 10.0, "spec": "interior", "source": "lab XRF batch 7"},
    {"component": "mlcc", "element": "Pd", "wt_pct": 32.0, "spec": "interior", "source": "lab ICP-MS batch 3"},
    {"component": "mlcc", "element": "Ag", "wt_pct": 28.0, "spec": "interior", "source": "lab ICP-MS batch 3"},
    {"component": "mlcc", "element": "Ni", "wt_pct": 25.0, "spec": "interior", "source": "lab ICP-MS batch 3"},
    {"component": "mlcc", "element": "Sn", "wt_pct": 15.0, "spec": "interior", "source": "lab ICP-MS batch 3"},
], columns=["component", "element", "wt_pct", "spec", "source"])


def main(out_path):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        LITERATURE.to_excel(writer, sheet_name="literature", index=False)
        EXPERIMENTAL.to_excel(writer, sheet_name="experimental", index=False)
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main(os.path.join(os.path.dirname(__file__), "..", "data", "components.xlsx"))
