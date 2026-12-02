import pytest

from pcb_crm import co2, crm, value


def test_crm_srm_classification():
    annex = crm.load_annex()
    res = crm.classify({"Cu": 0.01, "Pd": 0.001, "Sn": 0.05, "Au": 0.0001}, annex)
    assert res["total_crm_kg"] == pytest.approx(0.01 + 0.001)
    assert res["total_srm_kg"] == pytest.approx(0.01 + 0.001)
    assert res["elements"]["Sn"]["crm"] is False
    assert res["elements"]["Cu"]["srm"] is True
    assert res["elements"]["Pd"]["annex_I_entry"] == "platinum group metals"
    assert len(annex["raw"]["annex_I_strategic_raw_materials"]) == 17
    assert len(annex["raw"]["annex_II_critical_raw_materials"]) == 34


def test_pgm_and_cu_ni_are_both_crm_and_srm():
    annex = crm.load_annex()
    res = crm.classify({"Pd": 1e-4, "Pt": 1e-4, "Cu": 0.01, "Ni": 0.01, "Ta": 0.01, "Hf": 0.01}, annex)
    for el in ["Pd", "Pt", "Cu", "Ni"]:
        assert res["elements"][el]["crm"] is True
        assert res["elements"][el]["srm"] is True
    for el in ["Ta", "Hf"]:
        assert res["elements"][el]["crm"] is True
        assert res["elements"][el]["srm"] is False


def test_value_usd_per_kg_conversion_and_total():
    prices = value.load_prices()
    per_kg = prices["usd_per_kg"]
    assert per_kg["Au"] == pytest.approx(2386.0 * 1000 / 31.1034768, rel=1e-6)
    assert per_kg["Cu"] == pytest.approx(4.20 * 1000 / 453.59237, rel=1e-6)
    res = value.metal_values_usd({"Au": 0.001, "Sn": 0.01}, prices)
    assert res["total_usd"] == pytest.approx(0.001 * per_kg["Au"] + 0.01 * per_kg["Sn"])
    assert res["elements"]["Sn"]["value_usd"] is not None


def test_co2e():
    gwp = co2.load_gwp()
    res = co2.co2e_kg({"Cu": 0.01, "Au": 0.0001}, gwp)
    assert res["total_co2e_kg"] == pytest.approx(0.01 * gwp["gwp"]["Cu"] + 0.0001 * gwp["gwp"]["Au"])
    assert res["covered_mass_kg"] == pytest.approx(0.0101)
