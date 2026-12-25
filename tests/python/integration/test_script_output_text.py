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
    physical = {"storage_floor_respected": respected, "bess_power_kw": 1500 if respected else 0}
    monkeypatch.setattr(script, "_load", lambda name: physical if name == "tou_physical" else {})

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
