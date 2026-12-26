"""Private-wire contract prices are negotiated freely (Decree 57 Art. 6(1)(b) as amended by Decree 243/2026)."""

from __future__ import annotations

import warnings

import pytest

from scripts.python.reopt.dppa_settlement import PRIVATE_WIRE_SOUTH_CEILING_VND_PER_KWH, compute_dppa_annual_revenue


def test_a_price_above_the_evn_ceiling_is_a_normal_private_wire_price():
    strike = PRIVATE_WIRE_SOUTH_CEILING_VND_PER_KWH + 500.0
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        year = compute_dppa_annual_revenue([1_000.0] * 8760, [1_300.0] * 8760, strike, delivery_factor=1.0)
    assert year["total_settlement_vnd"] == pytest.approx(strike * 1_000.0 * 8760)
