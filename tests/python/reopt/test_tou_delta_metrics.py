"""The tariff comparison must fill every financial column from REopt's result keys."""

from __future__ import annotations

import json

from scripts.python.reopt import tou_financial_delta


def test_every_metric_is_filled(tmp_path):
    (tmp_path / "reopt-results.json").write_text(
        json.dumps({
            "status": "optimal",
            "Financial": {"lcc": 1.0, "npv": 2.0, "simple_payback_years": 3.0},
            "ElectricTariff": {"year_one_energy_cost_before_tax": 4.0},
            "ElectricUtility": {"annual_energy_supplied_kwh": 5.0},
            "PV": {"size_kw": 6.0, "year_one_energy_produced_kwh": 7.0},
        }),
        encoding="utf-8",
    )

    metrics = tou_financial_delta.extract_metrics(tmp_path)

    values = {key: metrics.get(key) for key in tou_financial_delta.FINANCIAL_KEYS}
    assert values == {
        "annual_energy_cost_usd": 4.0, "lifecycle_cost_usd": 1.0, "pv_capacity_kw": 6.0,
        "annual_pv_production_kwh": 7.0, "annual_grid_purchases_kwh": 5.0, "npv_usd": 2.0,
        "simple_payback_years": 3.0,
    }
