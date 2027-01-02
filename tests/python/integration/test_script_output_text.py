"""Hand-run scripts must not print raw placeholders, contradict their inputs or crash on a good result."""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
RAW_TOKEN = re.compile(r"\{\{[A-Z_]+\}\}")


@pytest.fixture
def load_script(monkeypatch):
    def load(relative: str):
        path = REPO_ROOT / "scripts" / "python" / relative
        monkeypatch.syspath_prepend(str(path.parent))
        spec = importlib.util.spec_from_file_location(path.stem, path)
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, path.stem, module)
        spec.loader.exec_module(module)
        return module

    return load


def test_north_thuan_phase_page_has_no_raw_token(load_script, tmp_path):
    script = load_script("integration/generate_north_thuan_phase_reports.py")
    phase = dict.fromkeys(
        ("input_output_html", "mermaid", "tools_html", "charts_html", "open_questions_html"), "x"
    )

    path = script.write_phase({"phase_name": "North Thuan Phase 1", **phase}, tmp_path)

    assert path.name == "2026-03-31-north-thuan-phase-1.html"
    assert RAW_TOKEN.findall(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("respected", [True, False])
def test_phase_cde_only_reports_a_failed_storage_floor_when_it_failed(load_script, monkeypatch, respected):
    script = load_script("integration/generate_saigon18_dppa_case_3_phase_cde_report.py")
    fixtures = {
        "phase-cd-combined": {"strike_vnd_per_kwh": 1817.75, "weighted_evn_vnd_per_kwh": 1913.42},
        "tou_physical": {
            "pv_size_kw": 4800.0,
            "bess_power_kw": 1500.0 if respected else 0.0,
            "bess_energy_kwh": 3300.0 if respected else 0.0,
            "storage_floor_respected": respected,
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
        "tou_benchmark": {"evn_total_cost_vnd": 352_058_000_000.0},
        "phase-e-controller-gap": {
            "controller": {
                "dispatch_results": {"bess_kw": 1000.0, "matched_kwh": 1430.0, "shortfall_kwh": 183_998_570.0},
                "settlement": {"blended_cost_vnd_per_kwh": 1914.0},
            },
            "optimizer": {"results": None, "settlement": None},
            "gap": {
                "bess_kw_delta": 0.0,
                "matched_kwh_delta": 0.0,
                "shortfall_kwh_delta": 0.0,
                "blended_cost_delta_vnd_per_kwh": 0.0,
            },
            "interpretation": "",
        },
    }
    monkeypatch.setattr(script, "_load", lambda name: fixtures[name])

    assert ("Storage floor FAILED" in script.build_phase_cde_html()) is not respected


@pytest.mark.parametrize("min_dscr, shown", [(1.4, "min DSCR 1.400"), (None, "min DSCR N/A")])
def test_phase_f_screening_can_advance_a_passing_case(load_script, min_dscr, shown):
    script = load_script("integration/analyze_saigon18_dppa_case_3_phase_f.py")

    decision, reason = script.screening_decision(1_000_000.0, min_dscr)

    assert decision == "advance"
    assert shown in reason


def test_deck_report_lists_every_verdict_it_counts(load_script):
    script = load_script("integration/ceba_deck/synthesize_md_report.py")

    lines = script._summary_block({"ok": 1, "calibrated": 3})

    counts = [int(line.split("|")[2]) for line in lines if line.startswith("| ") and "%" in line and "Total" not in line]
    assert sum(counts) == 4


def test_api_solve_summary_reads_a_wrapped_reply(load_script, monkeypatch, tmp_path, capsys):
    script = load_script("reopt/solve_via_api.py")
    scenario = tmp_path / "scenario.json"
    scenario.write_text(json.dumps({"Site": {}}), encoding="utf-8")
    reply = {
        "status": "optimal",
        "outputs": {"ElectricStorage": {"size_kw": 250, "size_kwh": 500}, "Financial": {"npv": 1234.0}},
    }
    monkeypatch.setattr(script, "load_api_key", lambda: "test-key")
    monkeypatch.setattr(script, "run_vietnam_reopt", lambda *_a, **_k: reply)
    monkeypatch.setattr(sys, "argv", ["x", "--scenario", str(scenario), "--output-dir", str(tmp_path / "out")])

    script.main()

    out = capsys.readouterr().out
    assert "250 kW  500 kWh" in out
    assert "1,234" in out
