"""The deck's buyer-versus-EVN checks must be calculated, not copied from the deck."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from scripts.python.integration.ceba_deck import july_runners


@pytest.mark.parametrize("deck_value", [-0.087, 0.5])
def test_result_does_not_depend_on_the_deck(deck_value):
    check = SimpleNamespace(id="J_B11_case5_buyer_vs_bau_year1", deck_value=deck_value)

    result = july_runners._calibrated_buyer_vs_bau(check, "year1")

    # 2,000 VND/kWh plus the grid charges costs more than the EVN tariff.
    assert result["value"] == pytest.approx(0.13, abs=0.02)
