"""Corrected Saigon18 DPPA Case 3 (26 Dec 2026) on the general offsite deal path.

Case 3 runs through ``run_offsite_dppa`` via ``generic_vn_dppa`` and
``analysis.developer_finance`` purely from its ``DealConfig`` JSON + extracted
inputs + REopt results — no bespoke Case 3 orchestrator and no import of
``integration.dppa_case_3`` from ``analysis``.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

import pytest
from reopt_pysam_vn.analysis import DealConfig, OffsiteDppaResult, run_offsite_dppa
from reopt_pysam_vn.analysis.developer_finance import (
    DeveloperFinanceSpec,
    find_strike,
    npv_with_safe_debt,
    screen_developer,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
DEAL_CONFIG_PATH = REPO_ROOT / "scenarios" / "case_studies" / "saigon18" / "dppa_case_3_deal_config.json"
EXTRACTED_PATH = REPO_ROOT / "data" / "interim" / "saigon18" / "2026-03-20_saigon18_extracted_inputs.json"
SCENARIO_PATH = REPO_ROOT / "scenarios" / "case_studies" / "saigon18" / "2026-12-26_saigon18_dppa-case-3_corrected.json"
DEC26_REPORT_PATH = REPO_ROOT / "reports" / "2026-12-26-dppa-case-3-corrected.json"


@pytest.fixture(scope="module")
def deal_config() -> DealConfig:
    return DealConfig.from_dict(json.loads(DEAL_CONFIG_PATH.read_text(encoding="utf-8-sig")))


@pytest.fixture(scope="module")
def extracted() -> dict[str, Any]:
    return json.loads(EXTRACTED_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def dec26_report() -> dict[str, Any]:
    return json.loads(DEC26_REPORT_PATH.read_text(encoding="utf-8"))


def _synthetic_pv_only_solve(production_factor: list[float], pv_kw: float, npv_usd: float) -> dict[str, Any]:
    y1 = [float(p) * pv_kw for p in production_factor[:8760]]
    total = sum(y1)
    return {
        "PV": {
            "size_kw": pv_kw,
            "year_one_energy_produced_kwh": total,
            "annual_energy_produced_kwh": total,
            "electric_to_load_series_kw": y1,
        },
        "ElectricStorage": {
            "size_kw": 1500.0,
            "size_kwh": 0.0,
            "storage_to_load_series_kw": [0.0] * 8760,
        },
        "Financial": {"npv": npv_usd},
    }


def _collect_numeric_diffs(actual: Any, expected: Any, path: str = "") -> list[tuple[str, float, float, float]]:
    if isinstance(actual, dict) and isinstance(expected, dict):
        assert set(actual) == set(expected), f"Key mismatch at {path}: {set(actual) ^ set(expected)}"
        diffs: list[tuple[str, float, float, float]] = []
        for key in expected:
            diffs.extend(_collect_numeric_diffs(actual[key], expected[key], f"{path}.{key}"))
        return diffs
    if isinstance(expected, bool) or isinstance(actual, bool):
        assert actual is expected, f"Bool mismatch at {path}: {actual!r} != {expected!r}"
        return []
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        denom = max(abs(float(expected)), 1e-12)
        return [(path, abs(float(actual) - float(expected)) / denom, float(actual), float(expected))]
    assert actual == expected, f"Value mismatch at {path}: {actual!r} != {expected!r}"
    return []


def test_analysis_package_never_imports_dppa_case_3():
    """No circular delegation: analysis/ owns the orchestration and never imports dppa_case_3."""
    analysis_dir = REPO_ROOT / "src" / "python" / "reopt_pysam_vn" / "analysis"
    for py_file in analysis_dir.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                assert "dppa_case_3" not in node.module, f"{py_file} imports {node.module}"
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    assert "dppa_case_3" not in alias.name, f"{py_file} imports {alias.name}"


def test_case_3_deal_config_runs_through_general_path_without_developer(deal_config, extracted):
    solar = [2_000.0 if 8 <= h % 24 < 16 else 0.0 for h in range(8760)]
    bess = [500.0 if 17 <= h % 24 < 20 else 0.0 for h in range(8760)]
    solve = {
        "PV": {
            "size_kw": 4_800.0,
            "year_one_energy_produced_kwh": 1.04 * sum(solar),
            "annual_energy_produced_kwh": sum(solar),
            "electric_to_load_series_kw": solar,
        },
        "ElectricStorage": {
            "size_kw": 1_500.0,
            "size_kwh": 1_650.0,
            "storage_to_load_series_kw": bess,
        },
        "Financial": {"npv": 1_982_571.1},
    }

    result = run_offsite_dppa(deal_config, extracted=extracted, results=solve, run_developer=False)

    assert isinstance(result, OffsiteDppaResult)
    assert result.case == "DPPA_CASE_3_SAIGON18"
    assert result.quality["orchestrator"] == "generic_vn_dppa"
    assert result.quality["solar_profile_source"] == "reopt_results"
    assert result.deal["strike_vnd_per_kwh"] == pytest.approx(1817.7527987896299, rel=1e-12)
    assert result.raw["case_summary"]["through_battery_kwh"] == pytest.approx(1.04 * sum(bess))
    assert "developer" not in result.raw["case_summary"]


def test_case_3_general_path_matches_dec26_report_field_by_field(deal_config, extracted, dec26_report):
    """Compare reconstructed PV-only solves against the tracked 26 Dec report.

    Allows 1e-5 relative tolerance only because REopt rounds
    ``year_one_energy_produced_kwh`` to the nearest integer in solve outputs;
    bit-exact parity (0 diff across all 414 numeric fields, including the
    battery solve) is verified against the pre-change baseline script.
    """
    scenario = json.loads(SCENARIO_PATH.read_text(encoding="utf-8"))
    no_min_solve = _synthetic_pv_only_solve(
        scenario["PV"]["production_factor_series"],
        4_800.0,
        dec26_report["cases"]["no-minimum"]["npv_to_a_self_owner_usd"],
    )
    wb_pf = [round(float(v), 6) for v in extracted["pv_production_factor_series"]]
    wb_solve = _synthetic_pv_only_solve(
        wb_pf,
        4_800.0,
        dec26_report["cases"]["workbook-solar"]["npv_to_a_self_owner_usd"],
    )

    for solve, ref_key in ((no_min_solve, "no-minimum"), (wb_solve, "workbook-solar")):
        result = run_offsite_dppa(deal_config, extracted=extracted, results=solve, run_developer=True)
        assert result.quality["orchestrator"] == "generic_vn_dppa"
        summary = result.raw["case_summary"]
        diffs = _collect_numeric_diffs(summary, dec26_report["cases"][ref_key])
        assert len(diffs) == 138
        worst = max(diffs, key=lambda item: item[1])
        assert worst[1] < 1e-5, f"{ref_key} worst rel diff {worst}"


def test_case_3_zero_plant_solve_returns_sizes_only(deal_config, extracted):
    solve = {
        "PV": {"size_kw": 0.0, "year_one_energy_produced_kwh": 0.0, "annual_energy_produced_kwh": 0.0},
        "ElectricStorage": {"size_kw": 0.0, "size_kwh": 0.0},
        "Financial": {"npv": 0.0},
    }
    result = run_offsite_dppa(deal_config, extracted=extracted, results=solve, run_developer=True)
    assert result.raw["case_summary"] == {"sizes": {"pv_kw": 0.0, "bess_kw": 0.0, "bess_kwh": 0.0}}


def test_developer_finance_spec_missing_field_raises_naming_field():
    with pytest.raises(ValueError, match="target_dscr"):
        DeveloperFinanceSpec.from_dict({"pv_usd_per_kw": 750.0})


def test_developer_finance_helpers_work_standalone(deal_config):
    spec = DeveloperFinanceSpec.from_dict(deal_config.finance)
    sun = [3_000.0 if 8 <= h % 24 < 16 else 0.0 for h in range(8760)]
    full = screen_developer(4_800.0, 1_650.0, sun, 1_300.0, spec)
    assert full["min_dscr"] < spec.target_dscr
    safe_npv = npv_with_safe_debt(4_800.0, 1_650.0, sun, 1_300.0, spec)
    assert safe_npv < full["npv_usd"]
    strike = find_strike(lambda s: s - 1_550.25)
    assert 1_550.25 <= strike <= 1_551.25


def test_unregistered_both_deal_ignores_reopt_results_unless_opted_in():
    """R1 regression: mode='both' passes onsite results to offsite; unregistered deals must ignore them."""
    deal = DealConfig.from_dict(
        {
            "case": "UNREGISTERED_BOTH_DEAL",
            "mode": "both",
            "contract": {"settlement_mechanism": "physical", "strike_vnd_per_kwh": 1200.0},
        }
    )
    extracted = {
        "loads_kw": [1000.0] * 8760,
        "generation_kw": [500.0] * 8760,
        "evn_tariff": {"tou_energy_rates_vnd_per_kwh": [2000.0] * 8760},
        "benchmark": {"weighted_evn_price_vnd_per_kwh": 2000.0, "wholesale_rate_vnd_per_kwh": 671.0},
    }
    onsite_results = {
        "PV": {"size_kw": 100.0, "electric_to_load_series_kw": [10.0] * 8760},
        "Financial": {},
    }
    without_results = run_offsite_dppa(deal, extracted=extracted, run_developer=False)
    with_results = run_offsite_dppa(deal, extracted=extracted, results=onsite_results, run_developer=False)
    assert with_results.to_dict() == without_results.to_dict()


def test_reopt_opted_in_deal_raises_orchestrator_input_error_on_missing_fields(deal_config, extracted):
    """R3 regression: missing REopt fields raise OrchestratorInputError naming the field."""
    from reopt_pysam_vn.analysis import OrchestratorInputError

    with pytest.raises(OrchestratorInputError, match="results"):
        run_offsite_dppa(deal_config, extracted=extracted, run_developer=False)
    with pytest.raises(OrchestratorInputError, match="npv"):
        run_offsite_dppa(
            deal_config,
            extracted=extracted,
            results={"PV": {"size_kw": 100.0, "year_one_energy_produced_kwh": 1000.0}, "Financial": {}},
            run_developer=False,
        )


def test_developer_screen_without_solve_caps_revenue_at_matched_load(deal_config):
    """R2/R4 regression: developer screen pays strike on matched energy only and requires plant.capacity_mwp."""
    from reopt_pysam_vn.analysis import OrchestratorInputError

    finance = dict(deal_config.finance)
    finance["developer_sensitivities"] = {}
    extracted = {
        "loads_kw": [1000.0] * 8760,
        "generation_kw": [3000.0 if 8 <= h % 24 < 16 else 0.0 for h in range(8760)],
        "evn_tariff": {"tou_energy_rates_vnd_per_kwh": [2000.0] * 8760},
        "benchmark": {"weighted_evn_price_vnd_per_kwh": 2000.0, "wholesale_rate_vnd_per_kwh": 671.0},
    }
    missing_cap = DealConfig.from_dict(
        {
            "case": "DEV_NO_CAP",
            "mode": "offsite_dppa",
            "contract": {"settlement_mechanism": "financial_cfd", "strike_vnd_per_kwh": 1500.0},
            "finance": finance,
        }
    )
    with pytest.raises(OrchestratorInputError, match="capacity_mwp"):
        run_offsite_dppa(missing_cap, extracted=extracted, run_developer=True)

    with_cap = DealConfig.from_dict(
        {
            "case": "DEV_EXCESS_GEN",
            "mode": "offsite_dppa",
            "plant": {"capacity_mwp": 3.0},
            "contract": {"settlement_mechanism": "financial_cfd", "strike_vnd_per_kwh": 1500.0},
            "finance": finance,
        }
    )
    res = run_offsite_dppa(with_cap, extracted=extracted, run_developer=True)
    dev_rev_vnd = res.raw["developer_finance"]["developer"]["first_year_revenue_usd"] * finance["exchange_rate_vnd_per_usd"]
    matched_rev_vnd = res.base_settlement["annual_summary"]["matched_mwh"] * 1000.0 * 1500.0
    assert dev_rev_vnd == pytest.approx(matched_rev_vnd, rel=1e-9)
