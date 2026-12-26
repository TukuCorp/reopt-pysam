"""The Case 3 developer must be paid for the energy its battery delivers."""

from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts" / "python" / "integration"
SOLVE = {
    "PV": {"electric_to_load_series_kw": [2.0] * 8760, "electric_to_grid_series_kw": [0.0] * 8760},
    "ElectricStorage": {"storage_to_load_series_kw": [1.0] * 8760},
}


@pytest.mark.parametrize("branch", ["phase_f", "phase_f_22kv"])
def test_battery_energy_earns_revenue(branch, monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    script = importlib.import_module(f"analyze_saigon18_dppa_case_3_{branch}")
    solve = tmp_path / "artifacts/results/saigon18/2026-04-21_saigon18_dppa-case-3_bounded-opt_22kv_reopt-results.json"
    solve.parent.mkdir(parents=True)
    solve.write_text(json.dumps(SOLVE), encoding="utf-8")
    seen = []
    monkeypatch.setattr(script, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(script, "ARTIFACT_DIR", tmp_path, raising=False)
    monkeypatch.setattr(script, "run_single_owner_model", lambda inputs: seen.append(inputs) or {"outputs": {}})
    monkeypatch.setattr("sys.argv", ["phase_f", "--reopt", str(solve), "--artifact-dir", str(tmp_path)])

    script.main()

    assert seen[0].annual_generation_kwh == pytest.approx(3.0 * 8760)
