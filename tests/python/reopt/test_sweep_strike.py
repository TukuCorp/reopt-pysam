"""The sensitivity sweep must price each strike, from the income REopt really reports."""

from __future__ import annotations

import csv
import json

import pytest

from scripts.python.reopt import sensitivity_sweep


def test_base_income_uses_the_reported_operating_savings():
    results = {"Financial": {"npv": 1.0, "year_one_total_operating_cost_savings_before_tax": 500.0}}

    assert sensitivity_sweep.extract_base_ebitda(results, 20)[0] == pytest.approx(500.0)


def test_a_higher_strike_earns_a_higher_return(tmp_path, monkeypatch):
    solve, out = tmp_path / "solve.json", tmp_path / "sweep.csv"
    solve.write_text(
        json.dumps({
            "Financial": {"npv": 1.0, "initial_capital_costs": 1_000.0},
            "PV": {"electric_to_load_series_kw": [1.0] * 8760},
            "ElectricStorage": {"storage_to_load_series_kw": [0.5] * 8760},
        }),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "sys.argv",
        ["sweep", "--reopt", str(solve), "--output", str(out),
         "--strike-min", "800", "--strike-max", "1400", "--strike-step", "300"],
    )

    sensitivity_sweep.main()

    npv = {}
    for row in csv.DictReader(out.open(encoding="utf-8")):
        npv.setdefault(row["strike_vnd_per_kwh"], float(row["equity_npv"]))
    assert npv["800"] < npv["1100"] < npv["1400"]
