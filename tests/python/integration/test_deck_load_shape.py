"""The deck's load-shape checks must cover a year and report their own numbers."""

from __future__ import annotations

from scripts.python.integration.ceba_deck import ceba_runners


def test_solar_covers_half_of_a_flat_load():
    result = ceba_runners.run_C02_load_shape_overlap(None)

    assert result["extra"]["matched_mwh"] == 43.8
    assert "50%" in result["value"]


def test_day_versus_night_reports_the_calculated_cost():
    value = ceba_runners.run_C06_daytime_vs_night_economics(None)["value"]

    assert "100% of the daytime load and 0% of the night load" in value
    assert "VND/kWh" in value
