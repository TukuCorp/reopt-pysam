"""Red/green tests for Task 2 Batch 2b: fail loudly on missing keys in Case 3 scripts."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "scripts" / "python" / "integration"


def _load_script(monkeypatch, name: str):
    path = SCRIPTS_DIR / name
    monkeypatch.syspath_prepend(str(path.parent))
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, path.stem, module)
    spec.loader.exec_module(module)
    return module


def _complete_phase_cde_artifacts(storage_ok: bool = True) -> dict[str, dict]:
    return {
        "phase-cd-combined": {
            "strike_vnd_per_kwh": 1817.75,
            "weighted_evn_vnd_per_kwh": 1913.42,
        },
        "tou_physical": {
            "pv_size_kw": 4800.0,
            "bess_power_kw": 1500.0 if storage_ok else 0.0,
            "bess_energy_kwh": 3300.0 if storage_ok else 0.0,
            "storage_floor_respected": storage_ok,
        },
        "tou_settlement": {
            "annual_load_kwh": 184_000_000.0,
            "matched_quantity_kwh": 5_000_000.0,
            "shortfall_quantity_kwh": 179_000_000.0,
            "blended_cost_vnd_per_kwh": 1917.0,
            "total_buyer_payment_vnd": 352_728_000_000.0,
            "buyer_savings_vs_evn_vnd": -670_000_000.0,
            "evn_matched_payment_vnd": 6_000_000_000.0,
            "dppa_charge_vnd": 2_616_700_000.0,
            "shortfall_payment_vnd": 342_500_000_000.0,
            "cfd_payment_vnd": 1_611_300_000.0,
            "market_reference_price_vnd_per_kwh": 1200.0,
            "contract_reference_price_vnd_per_kwh": 1150.0,
        },
        "tou_benchmark": {
            "evn_total_cost_vnd": 352_058_000_000.0,
        },
        "phase-e-controller-gap": {
            "controller": {
                "dispatch_results": {
                    "bess_kw": 1000.0,
                    "matched_kwh": 1430.0,
                    "shortfall_kwh": 183_998_570.0,
                },
                "settlement": {"blended_cost_vnd_per_kwh": 1914.0},
            },
            "optimizer": {
                "results": {
                    "bess_kw": 1500.0,
                    "matched_kwh": 5_000_000.0,
                    "shortfall_kwh": 179_000_000.0,
                },
                "settlement": {"blended_cost_vnd_per_kwh": 1917.0},
            },
            "gap": {
                "bess_kw_delta": 500.0,
                "matched_kwh_delta": 4_998_570.0,
                "shortfall_kwh_delta": -4_998_570.0,
                "blended_cost_delta_vnd_per_kwh": 3.0,
            },
            "interpretation": "Synthetic test interpretation.",
        },
    }


def test_phase_cde_report_fails_on_missing_field_and_renders_complete(monkeypatch):
    script = _load_script(monkeypatch, "generate_saigon18_dppa_case_3_phase_cde_report.py")
    complete = _complete_phase_cde_artifacts(storage_ok=True)
    monkeypatch.setattr(script, "_load", lambda name: complete[name])

    html = script.build_phase_cde_html()
    assert "1817.75 VND/kWh" in html
    assert "5,000,000" in html

    broken = _complete_phase_cde_artifacts(storage_ok=True)
    del broken["phase-cd-combined"]["strike_vnd_per_kwh"]
    monkeypatch.setattr(script, "_load", lambda name: broken[name])
    with pytest.raises(KeyError, match="strike_vnd_per_kwh"):
        script.build_phase_cde_html()


def test_phase_cd_fails_when_pv_size_or_energy_missing(monkeypatch):
    script = _load_script(monkeypatch, "analyze_saigon18_dppa_case_3_phase_cd.py")
    reopt = {
        "PV": {"size_kw": 4800.0, "year_one_energy_produced_kwh": 5_000_000.0},
        "ElectricStorage": {"size_kw": 1500.0, "size_kwh": 3300.0},
        "Financial": {"lcc": 100.0, "npv": 50.0, "initial_capital_costs": 200.0},
    }
    metrics = script.compute_storage_metrics(reopt, "tou")
    assert metrics["pv_size_kw"] == 4800.0
    assert metrics["pv_year_one_energy_kwh"] == 5_000_000.0

    del reopt["PV"]["size_kw"]
    with pytest.raises(KeyError, match="size_kw"):
        script.compute_storage_metrics(reopt, "tou")


def test_phase_e_fails_when_reopt_missing_size_kw(monkeypatch, tmp_path):
    script = _load_script(monkeypatch, "analyze_saigon18_dppa_case_3_phase_e.py")
    extracted = {
        "loads_kw": [100.0] * 8760,
        "assumptions": {},
        "cfmp_vnd_per_mwh": [1200.0] * 8760,
        "fmp_vnd_per_mwh": [1150.0] * 8760,
    }
    ext_path = tmp_path / "extracted.json"
    ext_path.write_text(json.dumps(extracted), encoding="utf-8")
    reopt_path = tmp_path / "reopt.json"
    reopt_path.write_text(json.dumps({"PV": {}, "ElectricStorage": {}}), encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        ["phase_e", "--extracted", str(ext_path), "--reopt", str(reopt_path), "--artifact-dir", str(tmp_path)],
    )
    with pytest.raises(KeyError, match="size_kw"):
        script.main()


def test_phase_f_report_builder_fails_on_missing_output_field(monkeypatch):
    script = _load_script(monkeypatch, "generate_phase_f_report.py")
    screening = {
        "inputs": {
            "pv_size_kw": 4800.0,
            "bess_size_kw": 1500.0,
            "bess_size_kwh": 3300.0,
            "capital_cost_usd": 5_000_000.0,
            "annual_gen_kwh": 5_200_000.0,
            "developer_rate_vnd_per_kwh": 1817.75,
            "developer_rate_usd_per_kwh": 0.0714,
            "strike_vnd_per_kwh": 1817.75,
            "dppa_adder_vnd_per_kwh": 523.34,
            "market_price_vnd_per_kwh": 1200.0,
            "kpp_factor": 1.027263,
            "fixed_om_usd_per_year": 28_800.0,
            "debt_fraction": 0.70,
            "developer_discount_rate": 0.08,
        },
        "decision": {"min_dscr": 0.52},
        "pysam": {
            "outputs": {
                "project_return_aftertax_npv_usd": -2_436_000.0,
                "project_return_aftertax_irr_fraction": None,
                "size_of_debt_usd": 3_500_000.0,
            },
            "annual_cashflows": [{"year": 1, "total_revenue_usd": 480_000.0, "debt_service_usd": 810_000.0, "dscr": 0.52}],
        },
    }
    sections = script.build_phase_f_sections(screening)
    assert "0.520" in sections["INPUT_OUTPUT_CONTENT"]
    assert "3,500,000" in sections["INPUT_OUTPUT_CONTENT"]

    del screening["pysam"]["outputs"]["size_of_debt_usd"]
    with pytest.raises(KeyError, match="size_of_debt_usd"):
        script.build_phase_f_sections(screening)


def test_phase_g_fails_when_buyer_payment_missing(monkeypatch):
    script = _load_script(monkeypatch, "analyze_saigon18_dppa_case_3_phase_g.py")
    artifacts = {
        script.TOU_PHYSICAL_PATH: {
            "pv_size_kw": 10.0,
            "bess_power_kw": 2.0,
            "bess_energy_kwh": 4.0,
            "capital_usd": 9_000.0,
            "lcc_usd": 5e12,
            "storage_floor_respected": True,
        },
        script.SETTLEMENT_PATH: {},  # missing total_buyer_payment_vnd
        script.BENCHMARK_PATH: {"evn_total_cost_vnd": 100.0, "evn_blended_cost_vnd_per_kwh": 1_900.0},
        script.RISK_PATH: {"matched_quantity_kwh": 30.0, "shortfall_quantity_kwh": 70.0},
        script.DEVELOPER_SCREENING_PATH: {"decision": {"npv_usd": -1.0, "min_dscr": 0.5}},
        script.KV22_SCREENING_PATH: {"decision": {"npv_usd": -1.0, "min_dscr": 0.5}},
    }
    monkeypatch.setattr(script, "_load", lambda path: artifacts.get(path, {}))
    monkeypatch.setattr(script, "_write", lambda path, data: None)
    with pytest.raises(KeyError, match="total_buyer_payment_vnd"):
        script.main()
