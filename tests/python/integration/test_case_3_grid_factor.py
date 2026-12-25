"""The Case 3 scenario must use the official grid factor from the data layer."""

from __future__ import annotations

from reopt_pysam_vn.reopt.preprocess import load_vietnam_data

from scripts.python.integration import build_saigon18_dppa_case_3_phase_c as phase_c


def test_scenario_uses_the_official_grid_factor():
    extracted = phase_c._load_json(phase_c.DEFAULT_EXTRACTED)
    scenario = phase_c.build_saigon18_case3_bounded_opt_scenario(extracted)

    factors = scenario["ElectricUtility"]["emissions_factor_series_lb_CO2_per_kwh"]
    assert set(factors) == {load_vietnam_data().emissions["grid_emission_factor_lb_CO2_per_kwh"]}
