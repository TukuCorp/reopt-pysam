"""Every Case 3 phase must use the same load-weighted EVN price and strike."""

from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest
from reopt_pysam_vn.integration import dppa_case_3

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts" / "python" / "integration"
# A load that only runs at 10:00, a peak hour on every day but Sunday.
EXTRACTED = {"loads_kw": [100.0 if h % 24 == 10 else 0.0 for h in range(8760)], "assumptions": {}}


@pytest.fixture
def run(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    source = tmp_path / "extracted.json"
    source.write_text(json.dumps(EXTRACTED), encoding="utf-8")

    def _run(name):
        script = importlib.import_module(f"analyze_saigon18_dppa_case_3_{name}")
        monkeypatch.setattr("sys.argv", [name, "--extracted", str(source), "--artifact-dir", str(tmp_path)])
        return script

    return _run


def test_phases_share_the_phase_a_price(run, monkeypatch, tmp_path):
    evn = dppa_case_3.build_dppa_case_3_input_package(EXTRACTED)["tariff"]["weighted_evn_vnd_per_kwh"]
    assert evn > 2_500  # mostly peak hours, far above the simple average

    benchmark = run("phase_cd").compute_evn_benchmark(EXTRACTED, "tou")
    assert benchmark["weighted_evn_vnd_per_kwh"] == pytest.approx(evn, abs=0.01)

    run("phase_e").main()
    gap = json.loads(next(tmp_path.glob("*controller*.json")).read_text(encoding="utf-8"))
    assert gap["controller"]["settlement"]["strike_vnd_per_kwh"] == pytest.approx(0.95 * evn, abs=0.01)

    phase_f, seen = run("phase_f"), []
    monkeypatch.setattr(phase_f, "run_single_owner_model", lambda inputs: seen.append(inputs) or {"outputs": {}})
    phase_f.main()
    assert seen[0].metadata["strike_vnd_per_kwh"] == pytest.approx(0.95 * evn, abs=0.01)


def test_the_22kv_scenario_has_saturday_peak_hours(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    build = importlib.import_module("build_saigon18_dppa_case_3_phase_c").build_22kv_two_part_scenario

    rates = build(EXTRACTED)["ElectricTariff"]["tou_energy_rates_per_kwh"]

    assert rates == dppa_case_3.load_saigon18_tou_series(EXTRACTED)
