"""The Case 3 controller proxy must see solar on every day and count its charging."""

from __future__ import annotations

import pytest

from scripts.python.integration.analyze_saigon18_dppa_case_3_phase_e import compute_controller_dispatch


def test_solar_repeats_daily_and_charging_is_counted():
    one, week = (
        compute_controller_dispatch([0.0] * 24 * days, pv_kw=100.0, bess_kw=10.0, bess_kwh=50.0)
        for days in (1, 7)
    )

    assert week["annual_pv_generation_kwh"] == pytest.approx(7 * one["annual_pv_generation_kwh"])
    assert week["annual_bess_charged_kwh"] > 0
