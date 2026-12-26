"""The Case 3 developer screenings must report the NPV and IRR the model returned."""

from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts" / "python" / "integration"
RESULT = {
    "status": "ok",
    "outputs": {
        "project_return_aftertax_npv_usd": -1_000.0,
        "project_return_aftertax_irr_fraction": 0.05,
        "min_dscr": 0.6,
    },
}


@pytest.mark.parametrize("branch", ["phase_f", "phase_f_22kv"])
def test_screening_reports_npv_and_irr(branch, monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    script = importlib.import_module(f"analyze_saigon18_dppa_case_3_{branch}")
    solve = tmp_path / "artifacts/results/saigon18/2026-04-21_saigon18_dppa-case-3_bounded-opt_22kv_reopt-results.json"
    solve.parent.mkdir(parents=True)
    solve.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(script, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(script, "ARTIFACT_DIR", tmp_path, raising=False)
    monkeypatch.setattr(script, "run_single_owner_model", lambda inputs: RESULT)
    monkeypatch.setattr("sys.argv", ["phase_f", "--artifact-dir", str(tmp_path)])

    script.main()

    screening = json.loads(next(tmp_path.glob("*developer-screening.json")).read_text(encoding="utf-8"))
    assert screening["decision"]["npv_usd"] == -1_000.0
    assert screening["decision"]["irr_fraction"] == 0.05
