import json
import os
from importlib import resources

from . import co2, composition, crm, detection, value


def load_variants(path=None):
    if path is None:
        with resources.files("pcb_crm.data").joinpath("component_variants.json").open(encoding="utf-8") as f:
            return json.load(f)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def assess(detections, comp_map, variants, normalize=False, composition_source="", mm_per_px=None):
    comp_masses = detection.component_masses(detections, variants, mm_per_px=mm_per_px)

    element_masses_kg = {}
    per_component_elements = {}
    for c in comp_masses:
        comp = comp_map.get(c["label"])
        if comp is None:
            raise KeyError(f"no composition rows for detected component '{c['label']}'")
        em = composition.element_masses_kg(c["total_g"], comp)
        per_component_elements[f"{c['label']}:{c['variant']}"] = {el: m * 1000.0 for el, m in em.items()}
        for el, m in em.items():
            element_masses_kg[el] = element_masses_kg.get(el, 0.0) + m

    annex = crm.load_annex()
    crm_result = crm.classify(element_masses_kg, annex)
    prices = value.load_prices()
    value_result = value.metal_values_usd(element_masses_kg, prices)
    gwp = co2.load_gwp()
    co2_result = co2.co2e_kg(element_masses_kg, gwp)

    elements = {}
    for el, mass_kg in sorted(element_masses_kg.items()):
        elements[el] = {
            "mass_kg": mass_kg,
            "mass_g": mass_kg * 1000.0,
            "crm": crm_result["elements"].get(el, {}).get("crm", False),
            "srm": crm_result["elements"].get(el, {}).get("srm", False),
            "value_usd": value_result["elements"].get(el, {}).get("value_usd"),
            "usd_per_kg": value_result["elements"].get(el, {}).get("usd_per_kg"),
            "co2e_kg": co2_result["elements"].get(el, {}).get("co2e_kg"),
            "gwp_kg_co2e_per_kg": co2_result["elements"].get(el, {}).get("gwp_kg_co2e_per_kg"),
        }

    results = {
        "composition_source": (composition_source or "composition") + (" (normalized to 100 wt%)" if normalize else ""),
        "components": comp_masses,
        "per_component_elements_g": per_component_elements,
        "elements": elements,
        "elements_mass_g": {el: e["mass_g"] for el, e in elements.items()},
        "crm": crm_result,
        "value": value_result,
        "co2": co2_result,
        "totals": {
            "mass_g": sum(element_masses_kg.values()) * 1000.0,
            "crm_g": crm_result["total_crm_kg"] * 1000.0,
            "srm_g": crm_result["total_srm_kg"] * 1000.0,
            "value_usd": value_result["total_usd"],
            "co2e_kg": co2_result["total_co2e_kg"],
        },
    }

    return results


def run(detections_path, components_xlsx, out_dir, normalize=False, variants_path=None, mm_per_px=None):
    os.makedirs(out_dir, exist_ok=True)
    variants = load_variants(variants_path)
    detections = detection.load_detections(detections_path)
    comp_data = composition.load_composition(components_xlsx, normalize=normalize)
    results = assess(detections, comp_data["composition"], variants, normalize=normalize, composition_source=comp_data["source"], mm_per_px=mm_per_px)
    results["composition_rows"] = comp_data.get("rows", [])

    results_path = os.path.join(out_dir, "results.json")
    with open(results_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    from .report import write_report
    report_path = write_report(results, os.path.join(out_dir, "report.html"))
    return {"results": results, "results_json": results_path, "report_html": report_path}
