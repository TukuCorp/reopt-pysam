"""The deck calibration must count year-0 equity and the battery replacement."""

from __future__ import annotations

import numpy_financial as npf
import pytest
from reopt_pysam_vn.pysam.single_owner import SingleOwnerInputs, run_single_owner_model

from scripts.python.integration.ceba_deck import calibrate_cases as cal


def test_payback_counts_the_equity():
    results = {"outputs": {}, "equity_aftertax_return_usd": [-300.0] + [100.0] * 6}

    # 300 in, 100 a year back: paid back after exactly 3 years.
    assert cal._metrics_from_results(results, 0.0)["payback_years"] == pytest.approx(3.0)


@pytest.mark.parametrize("case, deck_payback, deck_dscr", [("case_5", 9.1, 1.14), ("case_6", 4.7, 1.50)])
def test_the_calibration_adds_no_charges_the_deck_does_not_list(case, deck_payback, deck_dscr):
    framing = cal.CASE_FRAMING[case]
    solved = cal._solve_for_target_irr(
        case, framing["deck_target_seller_irr"], 1e5, 5e6, 0.0005, 30,
        framing["bess_replacement_year"], framing["bess_replacement_usd"],
    )

    metrics = cal._run_full_metrics(solved["capex_usd"], case)

    # PySAM's defaults add financing for a 100 MW plant, which pushed the build cost down to $281/kW or less.
    assert solved["capex_usd"] / cal.SOLAR_KWP > 500
    assert metrics["payback_years"] == pytest.approx(deck_payback, abs=0.3)
    assert metrics["min_dscr"] == pytest.approx(deck_dscr, abs=0.12)


def test_the_payback_series_is_after_income_tax():
    result = run_single_owner_model(SingleOwnerInputs(system_capacity_kw=1_000.0, ppa_price_input_usd_per_kwh=0.12))

    irr = result["outputs"]["project_return_aftertax_irr_fraction"]
    assert npf.irr(result["equity_aftertax_return_usd"]) == pytest.approx(irr, abs=1e-4)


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


def test_irr_is_found_when_pysam_gives_up():
    # At this build cost PySAM's own IRR search returns nothing, though the cash flow is ordinary.
    result = run_single_owner_model(SingleOwnerInputs(
        system_capacity_kw=cal.SOLAR_KWP, generation_profile_kw=cal._flat_pv_generation_profile(),
        installed_cost_usd=2_500_000.0, ppa_price_input_usd_per_kwh=cal.PPA_PRICE_INPUT_USD_PER_KWH,
        fixed_om_usd_per_year=37_500.0, analysis_years=25, zero_reference_plant_defaults=True,
    ))

    irr = result["outputs"]["project_return_aftertax_irr_fraction"]
    assert irr is not None
    assert npf.npv(irr, result["equity_aftertax_return_usd"]) == pytest.approx(0.0, abs=1.0)
