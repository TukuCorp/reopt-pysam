"""Both sides of the tariff comparison must solve with their own regime's rates."""

from __future__ import annotations

import json
import subprocess

import pytest
from reopt_pysam_vn.reopt import regime_runner

from scripts.python.reopt import run_tou_comparison

SITE = {"Site": {"latitude": 10.9, "longitude": 106.8}, "ElectricLoad": {"loads_kw": [1.0] * 8760, "year": 2024}}


@pytest.fixture
def legacy_evn_rates(tmp_path):
    source = tmp_path / "plain.json"
    source.write_text(json.dumps(SITE), encoding="utf-8")
    run = regime_runner.materialize_regime_scenario(
        source, run_tou_comparison.REGIME_LEGACY, "base", generated_root=tmp_path / "g", result_store_root=tmp_path / "r"
    )
    return run["scenario"]["ElectricTariff"]["tou_energy_rates_per_kwh"]


def _solved_rates(tmp_path, monkeypatch, baked):
    scenario = tmp_path / "site.json"
    scenario.write_text(json.dumps({**SITE, "ElectricTariff": {"tou_energy_rates_per_kwh": baked}}), encoding="utf-8")
    out = tmp_path / "out"
    # The rates are written before Julia starts, and CI has no Julia.
    monkeypatch.setattr(
        regime_runner, "_run_julia_scenario", lambda *args, **kwargs: subprocess.CompletedProcess([], 0, "", "")
    )
    monkeypatch.setattr("sys.argv", ["run", "--scenarios", str(scenario), "--output-root", str(out)])

    run_tou_comparison.main()

    return [
        found
        for path in out.rglob("*.json")
        if "base" not in path.parts and path.name != "manifest.json"
        and (found := json.loads(path.read_text(encoding="utf-8")).get("ElectricTariff", {}).get("tou_energy_rates_per_kwh"))
    ]


def test_the_two_regimes_get_different_hourly_rates(tmp_path, monkeypatch, legacy_evn_rates):
    # The scenario files carry EVN rates at an older exchange rate, about 4% higher.
    rates = _solved_rates(tmp_path, monkeypatch, [r * 1.04 for r in legacy_evn_rates])

    assert len(rates) >= 2
    assert rates[0] != rates[-1]


@pytest.mark.parametrize("kind", ["flat", "15% off EVN"])
def test_a_negotiated_price_is_not_replaced_by_evn_rates(kind, tmp_path, monkeypatch, legacy_evn_rates):
    baked = [0.055] * 8760 if kind == "flat" else [r * 0.85 for r in legacy_evn_rates]

    assert _solved_rates(tmp_path, monkeypatch, baked) == []
