import argparse
import os
import re
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from pcb_crm.ptable import by_symbol

VALID_SYMBOLS = set(by_symbol().keys())

COMPONENT_MAP = {
    "mlcc": "mlcc",
    "tantalum capacitor": "tantalum_capacitor",
    "resistor": "resistor",
    "coil": "coil",
    "chips (ic's)": "ic",
    "oscillator": "oscillator",
    "voltage regulator": "voltage_regulator",
    "aluminium film capacitor": "aluminium_film_capacitor",
    "various small chips": "various_small_chips",
}


def _is_number(x):
    if isinstance(x, (int, float)) and not pd.isna(x):
        return True
    if isinstance(x, str):
        return bool(re.fullmatch(r"\d+(\.\d+)?", x.strip()))
    return False


def _to_wt_pct(x):
    if isinstance(x, str):
        m = re.search(r"(\d+(?:\.\d+)?)\s*%", x)
        return float(m.group(1)) if m else None
    v = float(x)
    return v * 100.0 if v <= 1.0 else v


def _spec_like(x):
    if pd.isna(x):
        return False
    s = str(x).strip()
    return bool(s) and s not in VALID_SYMBOLS and not _is_number(x)


def clean_sem_edx(source_path, sheet="SEM-EDX_results"):
    raw = pd.read_excel(source_path, sheet_name=sheet)
    c0, c1, c2 = raw.columns[0], raw.columns[1], raw.columns[2]

    rows = []
    component = None
    section = None
    pending_elements = []
    last_low = ""
    for _, r in raw.iterrows():
        v0, v1, v2 = r[c0], r[c1], r[c2]
        if pd.notna(v0) and str(v0).strip() and _spec_like(v1):
            component = str(v0).strip()
            spec_raw, pair_start = v1, 2
        elif pd.notna(v1) and str(v1).strip():
            component = str(v1).strip()
            spec_raw, pair_start = v2, 3
        else:
            spec_raw, pair_start = v2, 3

        spec_txt = "" if pd.isna(spec_raw) else str(spec_raw).strip()
        low = spec_txt.lower()
        if "interior" in low or "wire" in low:
            section = "interior"
        elif "exterior" in low or "surface" in low:
            section = "surface"
        spec_for_row = section or "bulk"

        context = low or (last_low if last_low else "")
        if "connector" in context:
            comp = "connector"
        elif "chip surface" in context:
            comp = "ic"
        else:
            key = (component or "").lower().rstrip(":").strip()
            comp = COMPONENT_MAP.get(key, key)
        if low:
            last_low = low

        cells = [r[c] for c in raw.columns[pair_start:]]
        cur = None
        elems_in_row = []
        loose_nums = []
        for c in cells:
            s = c.strip() if isinstance(c, str) else c
            if isinstance(s, str) and s in VALID_SYMBOLS:
                cur = s
                elems_in_row.append(s)
            elif _is_number(c) or (isinstance(s, str) and "%" in s):
                wt = _to_wt_pct(c)
                if wt is None:
                    continue
                if cur is not None:
                    rows.append({"component": comp, "element": cur, "wt_pct": wt, "spec": spec_for_row, "source": "SEM-EDX"})
                    cur = None
                else:
                    loose_nums.append(wt)
        if elems_in_row and not loose_nums:
            pending_elements = elems_in_row
        elif loose_nums and not elems_in_row:
            for el, wt in zip(pending_elements, loose_nums):
                rows.append({"component": comp, "element": el, "wt_pct": wt, "spec": spec_for_row, "source": "SEM-EDX"})

    df = pd.DataFrame(rows, columns=["component", "element", "wt_pct", "spec", "source"])
    df = df.dropna(subset=["component", "element"])
    df = df[df["component"] != ""]
    df["wt_pct"] = df["wt_pct"].astype(float)
    return df


def refresh_experimental(components_path, source_path):
    experimental = clean_sem_edx(source_path)
    if os.path.exists(components_path):
        with pd.ExcelWriter(components_path, engine="openpyxl", mode="a", if_sheet_exists="replace") as writer:
            experimental.to_excel(writer, sheet_name="experimental", index=False)
    else:
        with pd.ExcelWriter(components_path, engine="openpyxl") as writer:
            experimental.to_excel(writer, sheet_name="experimental", index=False)
    return experimental


def main():
    parser = argparse.ArgumentParser(description="Import SEM-EDX results into the experimental sheet of components.xlsx")
    here = os.path.dirname(os.path.abspath(__file__))
    parser.add_argument("--source", default=os.path.join(here, "..", "data", "Element_analysis_PCB-components.xlsx"))
    parser.add_argument("--out", default=os.path.join(here, "..", "data", "components.xlsx"))
    args = parser.parse_args()
    df = refresh_experimental(args.out, args.source)
    print(f"imported {len(df)} SEM-EDX rows into {args.out}")
    print(df.groupby("component").size().to_string())


if __name__ == "__main__":
    main()
