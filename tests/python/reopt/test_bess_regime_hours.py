"""The battery dispatch study must use each regime's own tariff hours."""

from __future__ import annotations

from scripts.python.reopt.bess_dispatch_analysis import (
    load_regime_tou_periods,
    load_tou_periods_from_tariff,
)


def test_the_two_regimes_have_different_peak_hours():
    current = load_tou_periods_from_tariff()
    legacy = load_regime_tou_periods("decision_14_2025_legacy")

    assert legacy is not None
    assert current != legacy
