"""The procurement comparison must use EVN's hourly rates, not a flat stand-in."""

from __future__ import annotations

from pathlib import Path

from reopt_pysam_vn.integration.procurement import load_tariff_rates

VN_DATA = Path(__file__).resolve().parents[3] / "data" / "vietnam"


def test_rates_vary_by_hour_and_are_in_vnd():
    rates = load_tariff_rates(VN_DATA, "industrial", "medium_voltage_22kv_to_110kv")

    assert len(rates) == 8760
    assert len(set(rates)) == 3
    assert 500 < min(rates) < max(rates) < 10_000
