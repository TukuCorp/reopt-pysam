"""The deck's buyer-versus-EVN checks: calculated, not copied, and in the deck's own sign."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from scripts.python.integration.ceba_deck import july_runners, sweep_56


@pytest.mark.parametrize("deck_value", [-0.087, 0.5])
def test_result_does_not_depend_on_the_deck(deck_value):
    check = SimpleNamespace(id="J_B11_case5_buyer_vs_bau_year1", deck_value=deck_value)

    result = july_runners._calibrated_buyer_vs_bau(check, "year1")

    # Slides 23 and 24: a negative figure means the buyer pays MORE. The lean-battery case is -14.4%.
    assert result["value"] == pytest.approx(-0.144, abs=0.02)


@pytest.mark.parametrize("strike, volume, deck", [(2_000, 1.0, -0.14), (1_400, 1.0, -0.014), (1_300, 0.7, 0.005), (1_200, 1.0, 0.029)])
def test_sweep_reproduces_the_decks_buyer_column(strike, volume, deck):
    load, fmp = sweep_56._load_factory_load_8760(emivest=True), sweep_56.FMP_DECK_ANCHOR

    buyer = sweep_56._buyer_bill_8760(load, sweep_56.SOLAR_SHAPE, fmp, strike, volume)
    evn = sweep_56._bau_bill_8760(load, fmp)

    # The deck does not give its solar profile; another daylight shape moves these by about a point.
    # Solar shaped like the factory load gave +6% at 1,400 instead of -1.4%.
    assert 1.0 - buyer["lifetime_cum_vnd"] / evn["lifetime_cum_vnd"] == pytest.approx(deck, abs=0.02)


@pytest.mark.parametrize("runner", ["run_J_B21_sweep_offer_buyer", "run_J_B24_sweep_1200_buyer"])
def test_sweep_checks_use_the_deck_sign(runner, monkeypatch):
    gate = {"buyer_lifetime_delta_frac": 0.15, "buyer_pass": False, "seller_irr": 0.2, "min_dscr": 1.3}
    sweep = {"sweep": [{"strike_vnd_kwh": s, "contract_volume_pct": 1.0, "gate": gate} for s in (1_200, 2_000)]}
    monkeypatch.setitem(july_runners._CALIBRATION_CACHE, "sweep", sweep)

    assert getattr(july_runners, runner)(SimpleNamespace(deck_value=-0.14))["value"] == pytest.approx(-0.15)
