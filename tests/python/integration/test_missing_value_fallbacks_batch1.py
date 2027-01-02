"""Red/green tests for Task 2 Batch 2a: fail loudly on missing fields in live modules."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from reopt_pysam_vn.analysis.onsite import run_onsite
from reopt_pysam_vn.analysis.types import DealConfig
from reopt_pysam_vn.common.assumptions import analysis_years
from reopt_pysam_vn.integration.bridge import build_ninhsim_solar_storage_single_owner_inputs
from reopt_pysam_vn.integration.dppa_case_2 import (
    build_dppa_case_2_strike_sensitivity,
    build_scenario_dppa_case_2,
)
from reopt_pysam_vn.integration.dppa_case_3 import build_dppa_case_3_phase_a_definition
from reopt_pysam_vn.integration.matching import (
    FactoryProfile,
    match_projects_to_factory,
)
from reopt_pysam_vn.integration.procurement import (
    ProjectConfig,
    compare_procurement_options,
    evaluate_offsite,
    evaluate_onsite,
)
from reopt_pysam_vn.integration.project_catalog import ProjectRecord
from reopt_pysam_vn.reopt.preprocess import load_vietnam_data

REPO_ROOT = Path(__file__).resolve().parents[3]
SAIGON18_EXTRACTED = (
    REPO_ROOT / "data" / "interim" / "saigon18" / "2026-03-20_saigon18_extracted_inputs.json"
)


def _complete_onsite_results() -> dict:
    return {
        "PV": {
            "size_kw": 3000.0,
            "electric_to_load_series_kw": [100.0] * 8760,
            "electric_to_grid_series_kw": [10.0] * 8760,
        },
        "ElectricStorage": {
            "size_kw": 1000.0,
            "size_kwh": 2000.0,
            "storage_to_load_series_kw": [20.0] * 8760,
        },
        "ElectricUtility": {"electric_to_load_series_kw": [50.0] * 8760},
        "Financial": {"npv": 1_500_000.0, "lcc": 4_000_000.0},
    }


def _complete_ninhsim_solar_storage_inputs() -> tuple[dict, dict, dict]:
    results = {
        "PV": {
            "size_kw": 24_000.0,
            "electric_to_load_series_kw": [8_000.0] * 8760,
            "electric_to_grid_series_kw": [3_000.0] * 8760,
        },
        "ElectricStorage": {
            "size_kw": 4_000.0,
            "size_kwh": 16_000.0,
            "initial_capital_cost": 4_000_000.0,
            "storage_to_load_series_kw": [1_000.0] * 8760,
        },
        "ElectricUtility": {"electric_to_load_series_kw": [1_000.0] * 8760},
        "Financial": {
            "npv": 5_000_000.0,
            "initial_capital_costs": 22_000_000.0,
        },
    }
    scenario = {
        "Site": {
            "latitude": 12.5,
            "longitude": 109.0,
            "renewable_electricity_min_fraction": 0.60,
        },
        "PV": {"om_cost_per_kw": 6.0},
        "ElectricStorage": {"om_cost_fraction_of_installed_cost": 0.01},
        "Financial": {
            "analysis_years": 20,
            "owner_tax_rate_fraction": 0.0575,
            "owner_discount_rate_fraction": 0.08,
            "offtaker_discount_rate_fraction": 0.10,
            "elec_cost_escalation_rate_fraction": 0.05,
            "om_cost_escalation_rate_fraction": 0.04,
        },
        "_meta": {
            "requested_renewable_delivered_fraction_of_load": 0.60,
        },
    }
    extracted = {
        "loads_kw": [10_000.0] * 8760,
        "benchmark": {
            "annual_load_kwh": 87_600_000.0,
            "annual_load_gwh": 87.6,
            "weighted_evn_price_vnd_per_kwh": 2_000.0,
            "weighted_evn_price_usd_per_kwh": 2_000.0 / 26_400.0,
            "exchange_rate_vnd_per_usd": 26_400.0,
            "wholesale_rate_vnd_per_kwh": 671.0,
            "wholesale_rate_usd_per_kwh": 671.0 / 26_400.0,
        },
        "evn_tariff": {
            "tou_energy_rates_usd_per_kwh": [2_000.0 / 26_400.0] * 8760,
        },
    }
    return results, scenario, extracted


def test_assumptions_analysis_years_reads_vietnam_deal_defaults():
    vn = load_vietnam_data()
    assert analysis_years(vn) == 20


def test_onsite_fails_when_present_tech_block_omits_size_kw_or_loads_missing():
    deal = DealConfig.from_dict(
        {"case": "ONSITE_CHECK", "mode": "onsite", "contract": {"target_delivered_fraction": 0.6}}
    )
    bad_results = _complete_onsite_results()
    del bad_results["PV"]["size_kw"]
    with pytest.raises(ValueError, match="size_kw"):
        run_onsite(deal, results=bad_results, extracted={"loads_kw": [170.0] * 8760})

    with pytest.raises(ValueError, match="loads_kw"):
        run_onsite(deal, results=_complete_onsite_results(), extracted={})

    # Complete inputs (including omitted optional Wind block) still succeed unchanged.
    ok = run_onsite(deal, results=_complete_onsite_results(), extracted={"loads_kw": [170.0] * 8760})
    assert ok.sizing == {"pv_kw": 3000.0, "wind_kw": 0.0, "bess_power_kw": 1000.0, "bess_energy_kwh": 2000.0}


def test_bridge_ninhsim_solar_storage_requires_target_fraction_fields():
    results, scenario, extracted = _complete_ninhsim_solar_storage_inputs()

    no_min = copy.deepcopy(scenario)
    del no_min["Site"]["renewable_electricity_min_fraction"]
    with pytest.raises(ValueError, match="renewable_electricity_min_fraction"):
        build_ninhsim_solar_storage_single_owner_inputs(results, no_min, extracted)

    no_req = copy.deepcopy(scenario)
    del no_req["_meta"]["requested_renewable_delivered_fraction_of_load"]
    with pytest.raises(ValueError, match="requested_renewable_delivered_fraction_of_load"):
        build_ninhsim_solar_storage_single_owner_inputs(results, no_req, extracted)

    # Complete inputs still produce identical metadata and capacity.
    ok = build_ninhsim_solar_storage_single_owner_inputs(results, scenario, extracted)
    assert ok.metadata["requested_target_fraction"] == pytest.approx(0.60)
    assert ok.metadata["enforced_target_fraction"] == pytest.approx(0.60)
    assert ok.system_capacity_kw == pytest.approx(24_000.0)


def test_procurement_comparison_fails_when_exported_mwh_missing():
    loads = [1000.0] * 8760
    tariff = [2000.0] * 8760
    fmp = [1500.0] * 8760
    onsite_proj = ProjectConfig(
        project_id="on",
        name="Onsite",
        technology="solar",
        capacity_mw=2.0,
        grid_connection="onsite_private_wire",
        generation_profile_kw=[1200.0] * 8760,
        indicative_strike_vnd_kwh=1012.0,
    )
    offsite_proj = ProjectConfig(
        project_id="off",
        name="Offsite",
        technology="solar",
        capacity_mw=2.0,
        grid_connection="offsite_grid_connected",
        generation_profile_kw=[800.0] * 8760,
        indicative_strike_vnd_kwh=1800.0,
    )
    onsite_eval = evaluate_onsite(loads, onsite_proj, tariff)
    offsite_eval = evaluate_offsite(loads, offsite_proj, tariff, fmp)

    # Complete inputs succeed.
    comp = compare_procurement_options(onsite_eval, offsite_eval)
    assert comp.recommendation in ("onsite", "offsite", "neither")

    # Missing exported_mwh must stop the comparison naming the field.
    del onsite_eval.settlement.annual_summary["exported_mwh"]
    with pytest.raises(KeyError, match="exported_mwh"):
        compare_procurement_options(onsite_eval, offsite_eval)


def test_matching_rejects_unknown_project_technology():
    factory = FactoryProfile.from_annuals(
        name="Test Factory",
        region="south",
        annual_consumption_kwh=50_000_000.0,
        peak_demand_kw=10_000.0,
    )
    bogus = ProjectRecord(
        project_id="bad_tech",
        name="Mystery Gen",
        developer="Dev",
        location={"region": "south"},
        technology="tidal_mystery",
        capacity_mw=10.0,
        bess_mw=0.0,
        bess_mwh=0.0,
        grid_connection="offsite_grid_connected",
        indicative_strike_usc_kwh=6.5,
        available_from="2026",
        dppa_structure="virtual_cfd",
        status="operational",
        notes="",
    )
    with pytest.raises(ValueError, match="tidal_mystery"):
        match_projects_to_factory(factory, [bogus])


def test_dppa_case_2_requires_data_year_and_keeps_strike_sensitivity():
    extracted = {
        "site": {
            "latitude": 12.5,
            "longitude": 109.0,
            "customer_type": "industrial",
            "voltage_level": "medium_voltage_22kv_to_110kv",
            "region": "south",
        },
        "loads_kw": [100.0] * 8760,
        "evn_tariff": {"tou_energy_rates_vnd_per_kwh": [2000.0] * 8760},
        "benchmark": {"weighted_evn_price_vnd_per_kwh": 2000.0, "exchange_rate_vnd_per_usd": 26400.0},
    }
    with pytest.raises(KeyError, match="data_year"):
        build_scenario_dppa_case_2(extracted)

    extracted["data_year"] = 2024
    scenario = build_scenario_dppa_case_2(extracted)
    assert scenario["ElectricLoad"]["year"] == 2024

    # Strike sensitivity still resolves benchmark from site_load_basis cleanly.
    sett_inputs = {
        "market_reference_price_type": "fmp",
        "settlement_quantity_rule": "min_load_and_contracted_generation",
        "excess_generation_treatment": "excluded_from_buyer_settlement",
        "load_kwh_series": [100.0] * 8760,
        "contracted_generation_kwh_series": [80.0] * 8760,
        "market_reference_price_vnd_per_kwh_series": [1500.0] * 8760,
        "evn_retail_rate_vnd_per_kwh_series": [2000.0] * 8760,
        "strike_price_vnd_per_kwh": 1900.0,
        "dppa_adder_vnd_per_kwh": 523.34,
        "kpp_factor": 1.027263,
        "exchange_rate_vnd_per_usd": 26_400.0,
    }
    sens = build_dppa_case_2_strike_sensitivity(
        sett_inputs,
        {"financial": {}, "site_load_basis": {"weighted_evn_price_vnd_per_kwh": 2000.0}},
        strike_discount_fractions=(0.05,),
    )
    assert sens["strike_sweep_results"][0]["strike_price_vnd_per_kwh"] == pytest.approx(1900.0)


def test_dppa_case_3_phase_a_requires_peak_load_or_loads_kw():
    with pytest.raises(ValueError, match="peak_load_kw"):
        build_dppa_case_3_phase_a_definition({"assumptions": {}})

    extracted = json.loads(SAIGON18_EXTRACTED.read_text(encoding="utf-8"))
    phase_a = build_dppa_case_3_phase_a_definition(extracted)
    assert phase_a["site_load_basis"]["peak_load_kw"] > 0
