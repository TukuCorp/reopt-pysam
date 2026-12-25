"""The battery tornado chart must show a dearer battery paying back later."""

from __future__ import annotations

import pytest

from scripts.python.reopt.generate_bess_economics_report import tornado_bars


def test_capex_swings_move_payback_the_right_way():
    bars = tornado_bars(
        {"bess_capex_usd": 1_000.0, "regime_comparison": [{"net_arbitrage": {"net_usd": 100.0}}]}
    )
    ranges = {bar["label"]: (bar["lo"], bar["hi"]) for bar in bars}

    assert ranges["Capex +20%"] == pytest.approx((10.0, 12.0))
    assert ranges["Capex −20%"] == pytest.approx((8.0, 10.0))
