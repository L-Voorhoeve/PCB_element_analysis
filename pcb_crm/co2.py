import json
from importlib import resources


def load_gwp(path=None):
    if path is None:
        with resources.files("pcb_crm.data").joinpath("nuss_eckelman_s38.json").open(encoding="utf-8") as f:
            data = json.load(f)
    else:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    return {"source": data["source"], "unit": data["unit"], "gwp": data["gwp_kg_co2e_per_kg"]}


def co2e_kg(element_masses_kg, gwp_table):
    gwp = gwp_table["gwp"]
    per_element = {}
    total = 0.0
    covered = 0.0
    for el, mass in sorted(element_masses_kg.items()):
        factor = gwp.get(el)
        co2 = mass * factor if factor is not None else None
        if co2 is not None:
            total += co2
            covered += mass
        per_element[el] = {"mass_kg": mass, "gwp_kg_co2e_per_kg": factor, "co2e_kg": co2}
    return {
        "total_co2e_kg": total,
        "covered_mass_kg": covered,
        "elements": per_element,
    }
