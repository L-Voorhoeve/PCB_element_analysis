import pandas as pd


def _normalize_columns(df):
    df.columns = [str(c).strip().lower() for c in df.columns]
    return df


def _sheet_frames(path):
    xl = pd.ExcelFile(path)
    frames = {}
    for name in xl.sheet_names:
        frames[name.strip().lower()] = _normalize_columns(xl.parse(name))
    return frames


def _reduce_rows(rows, preferred_spec):
    specs = [str(r.get("spec", "")).strip().lower() for r in rows]
    preferred = [r for r, s in zip(rows, specs) if s == preferred_spec]
    chosen = preferred if preferred else rows
    return sum(float(r["wt_pct"]) for r in chosen) / len(chosen)


def load_composition(path, normalize=False, preferred_spec="interior"):
    frames = _sheet_frames(path)
    experimental = frames.get("experimental")
    literature = frames.get("literature")
    if experimental is None and literature is None:
        merged = pd.concat([df for df in frames.values()], ignore_index=True)
        source = "single sheet"
    else:
        parts = []
        if literature is not None:
            lit = literature.copy()
            lit["_sheet"] = "literature"
            parts.append(lit)
        if experimental is not None:
            exp = experimental.copy()
            exp["_sheet"] = "experimental"
            parts.append(exp)
        merged = pd.concat(parts, ignore_index=True)
        source = "experimental overrides literature"

    merged["component"] = merged["component"].astype(str).str.strip().str.lower()
    merged["element"] = merged["element"].astype(str).str.strip()

    composition = {}
    provenance = []
    for (component, element), grp in merged.groupby(["component", "element"], sort=True):
        exp_rows = [r for r in grp.to_dict("records") if r["_sheet"] == "experimental"]
        rows = exp_rows if exp_rows else list(grp.to_dict("records"))
        wt = _reduce_rows(rows, preferred_spec)
        composition.setdefault(component, {})[element] = wt
        specs = [str(r.get("spec", "")).strip().lower() for r in rows]
        preferred = [r for r, s in zip(rows, specs) if s == preferred_spec]
        for r in (preferred if preferred else rows):
            prov = {"component": component, "element": element, "wt_pct": float(r["wt_pct"]), "spec": r.get("spec", ""), "source": r.get("source", "")}
            for col in ["url", "year", "method", "confidence"]:
                if col in r:
                    prov[col] = r.get(col, "")
            provenance.append(prov)

    if normalize:
        for component, elements in composition.items():
            total = sum(elements.values())
            if total > 0:
                for element in elements:
                    elements[element] = elements[element] / total * 100.0

    return {"source": source, "composition": composition, "rows": provenance}


def element_masses_kg(component_mass_g, comp):
    masses = {}
    for element, wt_pct in comp.items():
        masses[element] = masses.get(element, 0.0) + component_mass_g * wt_pct / 100.0 / 1000.0
    return masses
