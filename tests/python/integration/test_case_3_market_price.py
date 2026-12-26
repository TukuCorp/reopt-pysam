"""Case 3 market prices are VND/kWh, and the developer earns the strike, not the grid's charges."""

from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest
from reopt_pysam_vn.integration import dppa_case_3

ROOT = Path(__file__).resolve().parents[3]
EXTRACTED = ROOT / "data" / "interim" / "saigon18" / "2026-03-20_saigon18_extracted_inputs.json"


def test_market_prices_are_a_real_wholesale_price():
    extracted = json.loads(EXTRACTED.read_text(encoding="utf-8"))

    # The source keys say MWh, but the values are VND/kWh; Vietnam's 2025 average was about 1,427.
    assert sum(dppa_case_3.load_saigon18_fmp_series(extracted)) / 8760 == pytest.approx(1_427, abs=1)
    assert sum(dppa_case_3.load_saigon18_cfmp_series(extracted)) / 8760 == pytest.approx(1_465, abs=1)


@pytest.mark.parametrize("branch", ["phase_f", "phase_f_22kv"])
def test_the_developer_earns_the_strike(branch, monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(ROOT / "scripts" / "python" / "integration"))
    script = importlib.import_module(f"analyze_saigon18_dppa_case_3_{branch}")
    solve = tmp_path / "artifacts/results/saigon18/2026-04-21_saigon18_dppa-case-3_bounded-opt_22kv_reopt-results.json"
    solve.parent.mkdir(parents=True)
    solve.write_text("{}", encoding="utf-8")
    seen = []
    monkeypatch.setattr(script, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(script, "ARTIFACT_DIR", tmp_path, raising=False)
    monkeypatch.setattr(script, "run_single_owner_model", lambda inputs: seen.append(inputs) or {"outputs": {}})
    monkeypatch.setattr("sys.argv", ["phase_f", "--reopt", str(solve), "--artifact-dir", str(tmp_path)])

    script.main()

    # Under a CfD the market pays the market price and the buyer tops it up to the strike.
    strike = 0.95 * dppa_case_3.load_weighted_evn_vnd_per_kwh(json.loads(EXTRACTED.read_text(encoding="utf-8")))
    assert seen[0].ppa_price_input_usd_per_kwh * script.EXCHANGE_RATE == pytest.approx(strike)
