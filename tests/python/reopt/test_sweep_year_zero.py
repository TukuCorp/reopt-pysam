"""The sensitivity sweep must pay equity in year 0, before the first year's income."""

from __future__ import annotations

import pytest

from scripts.python.reopt.sensitivity_sweep import compute_equity_irr


def test_equity_is_paid_a_year_before_the_first_income():
    result = compute_equity_irr(
        ebitda_series=[110.0], total_capex=100.0, debt_fraction=0.0,
        interest_rate=0.08, debt_tenor_years=1, analysis_years=1,
    )

    assert result["equity_irr"] == pytest.approx(0.10)
