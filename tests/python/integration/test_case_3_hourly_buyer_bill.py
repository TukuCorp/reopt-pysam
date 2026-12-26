"""The Case 3 buyer's bill must be settled hour by hour on the energy that reaches the factory."""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest
from reopt_pysam_vn.integration import dppa_case_3

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts" / "python" / "integration"
NIGHT_PRICE, NOON_PRICE, SPREAD = 2_500.0, 1_000.0, 50.0
EXTRACTED = {
    "loads_kw": [100.0] * 8760,
    "assumptions": {},
    "cfmp_vnd_per_mwh": [NOON_PRICE if h % 24 == 12 else NIGHT_PRICE for h in range(8760)],
    "fmp_vnd_per_mwh": [NOON_PRICE - SPREAD if h % 24 == 12 else NIGHT_PRICE - SPREAD for h in range(8760)],
}
# Solar at noon, battery at 18:00 (a peak hour), and solar output that was curtailed.
SOLVE = {
    "PV": {
        "size_kw": 100.0,
        "year_one_energy_produced_kwh": 99_999.0,
        "electric_to_load_series_kw": [10.0 if h % 24 == 12 else 0.0 for h in range(8760)],
    },
    "ElectricStorage": {"storage_to_load_series_kw": [5.0 if h % 24 == 18 else 0.0 for h in range(8760)]},
}
STRIKE = 2_000.0


@pytest.fixture
def phase_cd(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    return importlib.import_module("analyze_saigon18_dppa_case_3_phase_cd")


def test_each_hour_replaces_that_hours_evn_price(phase_cd):
    bill = phase_cd.compute_buyer_settlement(SOLVE, EXTRACTED, "tou", STRIKE)

    assert bill["matched_quantity_kwh"] == pytest.approx(15.0 * 365)
    evn = dppa_case_3.load_saigon18_tou_series(EXTRACTED)
    grid = dppa_case_3.DEFAULT_DPPA_ADDER_VND_PER_KWH
    losses = dppa_case_3.DEFAULT_KPP_FACTOR - 1.0
    # The source workbook bills energy at CFMP x Kpp but settles the contract on FMP.
    saving = sum(
        10.0 * (evn[d * 24 + 12] - STRIKE - grid - losses * NOON_PRICE - SPREAD)
        + 5.0 * (evn[d * 24 + 18] - STRIKE - grid - losses * NIGHT_PRICE - SPREAD)
        for d in range(365)
    )
    assert bill["buyer_savings_vs_evn_vnd"] == pytest.approx(saving, abs=1.0)
    # Each payment follows from the price printed next to it.
    matched = bill["matched_quantity_kwh"]
    contract = matched * (STRIKE - bill["contract_reference_price_vnd_per_kwh"])
    assert bill["cfd_payment_vnd"] == pytest.approx(contract, rel=1e-6)
    energy = matched * bill["market_reference_price_vnd_per_kwh"] * dppa_case_3.DEFAULT_KPP_FACTOR
    assert bill["evn_matched_payment_vnd"] == pytest.approx(energy, rel=1e-6)


def test_hours_when_the_buyer_gets_money_back_are_counted(phase_cd):
    risk = phase_cd.compute_contract_risk(SOLVE, EXTRACTED, "tou", STRIKE)

    # At 18:00 the market price is above the strike.
    assert risk["hours_with_negative_cfd_credit"] == 365


def test_the_battery_output_is_read_from_the_solve(phase_cd):
    assert phase_cd.compute_storage_metrics(SOLVE, "tou")["bess_year_one_energy_discharged_kwh"] == 5.0 * 365
