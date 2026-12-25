"""Both sides of the tariff comparison must solve with their own regime's rates."""

from __future__ import annotations

import json
import subprocess

from reopt_pysam_vn.reopt import regime_runner

from scripts.python.reopt import run_tou_comparison


def test_the_two_regimes_get_different_hourly_rates(tmp_path, monkeypatch):
    scenario = tmp_path / "site.json"
    scenario.write_text(
        json.dumps({
            "Site": {"latitude": 10.9, "longitude": 106.8},
            "ElectricLoad": {"loads_kw": [1.0] * 8760, "year": 2024},
            "ElectricTariff": {"tou_energy_rates_per_kwh": [0.07] * 8760},
        }),
        encoding="utf-8",
    )
    out = tmp_path / "out"
    # The rates are written before Julia starts, and CI has no Julia.
    monkeypatch.setattr(
        regime_runner, "_run_julia_scenario", lambda *args, **kwargs: subprocess.CompletedProcess([], 0, "", "")
    )
    monkeypatch.setattr("sys.argv", ["run", "--scenarios", str(scenario), "--output-root", str(out)])

    run_tou_comparison.main()

    rates = [
        found
        for path in out.rglob("*.json")
        if "base" not in path.parent.name and path.name != "manifest.json"
        and (found := json.loads(path.read_text(encoding="utf-8")).get("ElectricTariff", {}).get("tou_energy_rates_per_kwh"))
    ]
    assert len(rates) >= 2
    assert rates[0] != rates[-1]
