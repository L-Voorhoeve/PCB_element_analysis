import json
from importlib import resources


def load_annex(path=None):
    if path is None:
        with resources.files("pcb_crm.data").joinpath("eu_crm_annex.json").open(encoding="utf-8") as f:
            data = json.load(f)
    else:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    srm = {}
    for item in data["annex_I_strategic_raw_materials"]:
        for el in item["elements"]:
            srm[el] = item["entry"]
    crm = {}
    for item in data["annex_II_critical_raw_materials"]:
        for el in item["elements"]:
            crm[el] = item["entry"]
    return {"srm": srm, "crm": crm, "raw": data}


def classify(element_masses_kg, annex):
    crm_map = annex["crm"]
    srm_map = annex["srm"]
    per_element = {}
    total_crm = 0.0
    total_srm = 0.0
    for el, mass in sorted(element_masses_kg.items()):
        is_crm = el in crm_map
        is_srm = el in srm_map
        if is_crm:
            total_crm += mass
        if is_srm:
            total_srm += mass
        per_element[el] = {
            "mass_kg": mass,
            "crm": is_crm,
            "srm": is_srm,
            "annex_II_entry": crm_map.get(el),
            "annex_I_entry": srm_map.get(el),
        }
    return {
        "total_crm_kg": total_crm,
        "total_srm_kg": total_srm,
        "elements": per_element,
    }
