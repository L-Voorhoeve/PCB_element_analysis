import json
from importlib import resources

TROY_OZ_G = 31.1034768
LB_G = 453.59237


def _usd_per_kg(price, unit):
    if unit == "USD/troy_oz":
        return price * 1000.0 / TROY_OZ_G
    if unit == "USD/lb":
        return price * 1000.0 / LB_G
    if unit == "USD/t":
        return price / 1000.0
    raise ValueError(f"unsupported price unit: {unit}")


def load_prices(path=None):
    if path is None:
        with resources.files("pcb_crm.data").joinpath("usgs_mcs2025_prices.json").open(encoding="utf-8") as f:
            data = json.load(f)
    else:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    per_kg = {el: _usd_per_kg(v["price"], v["unit"]) for el, v in data["prices"].items()}
    return {"source": data["source"], "year": data["year"], "currency": data["currency"], "usd_per_kg": per_kg, "raw": data["prices"]}


def metal_values_usd(element_masses_kg, prices):
    per_kg = prices["usd_per_kg"]
    per_element = {}
    total = 0.0
    for el, mass in sorted(element_masses_kg.items()):
        price = per_kg.get(el)
        value = mass * price if price is not None else None
        if value is not None:
            total += value
        per_element[el] = {"mass_kg": mass, "usd_per_kg": price, "value_usd": value}
    return {"total_usd": total, "elements": per_element}
