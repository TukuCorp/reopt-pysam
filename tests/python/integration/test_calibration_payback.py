"""The deck calibration must count year-0 equity and the battery replacement."""

from __future__ import annotations

import pytest
from reopt_pysam_vn.pysam.single_owner import SingleOwnerInputs, run_single_owner_model

from scripts.python.integration.ceba_deck import calibrate_cases as cal


def test_payback_counts_the_equity():
    results = {
        "outputs": {"size_of_debt_usd": 700.0, "debt_fraction": 0.7},
        "annual_cashflows": [{"aftertax_cashflow_usd": 100.0}] * 6,
    }

    assert cal._metrics_from_results(results, 0.0)["payback_years"] == 4


def _npv(one_off):
    inputs = SingleOwnerInputs(
        system_capacity_kw=1_000.0, one_off_costs_usd_by_year=one_off,
        zero_reference_plant_defaults=True,  # no operating reserve to pre-fund the cost
    )
    return run_single_owner_model(inputs)["outputs"]["project_return_aftertax_npv_usd"]


def test_battery_swap_costs_its_after_tax_present_value():
    base = _npv({})

    # A zero cost moves the model onto its yearly schedule, which must not change the result.
    assert _npv({11: 0.0}) == pytest.approx(base, rel=1e-6)
    # Defaults: 8% real, 3.5% inflation, 20% tax.
    expected = 100_000.0 * (1 - 0.20) / (1.08 * 1.035) ** 11
    assert base - _npv({11: 100_000.0}) == pytest.approx(expected, rel=0.01)
