"""Every PV array in a scenario must get the Vietnam cost defaults."""

from __future__ import annotations

from reopt_pysam_vn.reopt.preprocess import apply_vietnam_defaults, load_vietnam_data


def test_second_array_gets_the_same_cost_as_the_first():
    scenario = {
        "Site": {"latitude": 10.9, "longitude": 106.8},
        "ElectricLoad": {"loads_kw": [1.0] * 8760, "year": 2024},
        "PV": [{"name": "roof"}, {"name": "ground"}],
    }

    result = apply_vietnam_defaults(scenario, load_vietnam_data())

    roof, ground = result["PV"]
    assert ground["installed_cost_per_kw"] == roof["installed_cost_per_kw"]
    assert ground["om_cost_per_kw"] == roof["om_cost_per_kw"]
