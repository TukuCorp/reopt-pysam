"""Work out what the corrected Case 3 means for the buyer and the developer.

Reads the solves made by ``scripts/julia/solve_offline.jl`` and writes one JSON file, which
holds every number the corrected report prints.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy_financial as npf
from reopt_pysam_vn.integration.dppa_case_3 import (
    delivered_energy_series,
    load_saigon18_cfmp_series,
    load_saigon18_fmp_series,
    load_saigon18_load_series,
    load_saigon18_tou_series,
    load_weighted_evn_vnd_per_kwh,
)
from reopt_pysam_vn.integration.dppa_settlement_design import DEFAULT_DPPA_ADDER_VND_PER_KWH, DEFAULT_KPP_FACTOR
from reopt_pysam_vn.integration.settlement import ContractParams, compute_hourly_settlement
from reopt_pysam_vn.pysam.single_owner import build_single_owner_inputs, run_single_owner_model
from reopt_pysam_vn.reopt.preprocess import build_evn_tou_series_vnd_per_kwh, load_vietnam_data

from scripts.python.integration.build_saigon18_case_3_corrected_scenario import (
    BESS_OM_USD_PER_KWH,
    BESS_REPLACEMENT_USD_PER_KWH,
    BESS_USD_PER_KWH,
    EXCHANGE_RATE,
    EXTRACTED,
    INSURANCE_FRACTION,
    PV_OM_USD_PER_KW,
    REPO_ROOT,
    SCENARIO,
)

RESULT_DIR = REPO_ROOT / "artifacts" / "results" / "saigon18"
OUT = REPO_ROOT / "reports" / "2026-12-26-dppa-case-3-corrected.json"
PV_USD_PER_KW = 750.0
PANEL_WEAR = 0.0055  # a year, workbook
STRIKE_DISCOUNT = 0.05
TARGET_DSCR = 1.3  # the workbook's lender test
RESERVE_YEARS = range(7, 11)  # the workbook sets the battery replacement aside in four equal parts
# The workbook's other costs and tax rules, which the April case left out.
WORKBOOK_TAX = (0.0,) * 4 + (0.05,) * 9 + (0.10,) * 2 + (0.20,) * 5  # Financial row 131
WORKBOOK_EXTRAS = {
    "150 USD/kWp of site and other costs (workbook)": {"other_capex_usd_per_kw": 150.0},  # K43 and land
    "4 USD/kWp a year of other running costs, 99% availability (workbook)": {
        "other_om_usd_per_kw": 4.0,  # K31 and K32
        "availability": 0.99,  # K22
    },
    "tax holiday, then lower rates to year 15 (workbook)": {"tax_by_year": WORKBOOK_TAX},
    "depreciation over 20 years, not 15 (workbook)": {"depreciation": "vn_sl_20yr"},  # K44
    "exchange rate 26,000 VND per USD (workbook)": {"exchange_rate": 26_000.0},
}
ALL_WORKBOOK = "all five workbook items together"
VOLUME_LOSS_K = 1.02  # the workbook settles on output / (k x Kpp)
TARIFF_VOLTAGE = "high_voltage_above_35kv_below_220kv"  # the case's 3,266 / 1,811 / 1,146 VND/kWh are this class

# What the published report says, word for word where it is text.
PUBLISHED_REPORT = "reports/archive/2026-04/2026-04-21-dppa-case-3-final.html"


def settle_buyer(delivered: list[float], extracted: dict, strike: float, tariff: list[float] | None = None) -> dict:
    """The factory's yearly bill under the contract, hour by hour, against buying all power from EVN."""
    load = load_saigon18_load_series(extracted)
    tariff = tariff or load_saigon18_tou_series(extracted)
    year = compute_hourly_settlement(
        load,
        delivered,
        tariff,
        load_saigon18_fmp_series(extracted),
        ContractParams(
            mode="virtual_cfd",
            strike_vnd_kwh=strike,
            dppa_adder_vnd_kwh=DEFAULT_DPPA_ADDER_VND_PER_KWH,
            kpp_pct=(DEFAULT_KPP_FACTOR - 1.0) * 100.0,
        ),
        energy_price_vnd_kwh=load_saigon18_cfmp_series(extracted),
    ).annual_summary
    evn = sum(kw * rate for kw, rate in zip(load, tariff))
    matched = year["matched_mwh"] * 1000.0
    extra = year["buyer_cost_vnd"] - evn
    return {
        "load_kwh": sum(load),
        "matched_kwh": matched,
        "bill_vnd": year["buyer_cost_vnd"],
        "evn_bill_vnd": evn,
        "extra_cost_vnd": extra,
        "extra_cost_fraction": extra / evn,
        # The bill rises by one dong per matched kWh for each dong on the strike.
        "break_even_strike_vnd": strike - extra / matched,
    }


def screen_developer(
    pv_kw: float,
    bess_kwh: float,
    delivered: list[float],
    strike: float,
    *,
    exchange_rate: float = EXCHANGE_RATE,
    replacement_usd_per_kwh: float = BESS_REPLACEMENT_USD_PER_KWH,
    other_capex_usd_per_kw: float = 0.0,
    panel_wear: float = PANEL_WEAR,
    other_om_usd_per_kw: float = 0.0,
    availability: float = 1.0,
    tax_by_year: tuple[float, ...] = (),
    depreciation: str = "vn_sl_15yr",
) -> dict:
    """The developer's returns when the strike is its only income."""
    capex = pv_kw * (PV_USD_PER_KW + other_capex_usd_per_kw) + bess_kwh * BESS_USD_PER_KWH
    replacement = bess_kwh * replacement_usd_per_kwh
    delivered = [kwh * availability for kwh in delivered]
    result = run_single_owner_model(
        build_single_owner_inputs(
            system_capacity_kw=pv_kw,
            generation_profile_kw=delivered,
            annual_generation_kwh=sum(delivered),
            installed_cost_usd=capex,
            fixed_om_usd_per_year=pv_kw * (PV_OM_USD_PER_KW + other_om_usd_per_kw) + bess_kwh * BESS_OM_USD_PER_KWH + capex * INSURANCE_FRACTION,
            ppa_price_input_usd_per_kwh=strike / exchange_rate,
            analysis_years=20,
            debt_fraction=0.70,
            owner_tax_rate_fraction=0.20,
            owner_tax_rate_by_year=tax_by_year,
            depreciation_schedule=depreciation,
            owner_discount_rate_fraction=0.08,
            inflation_rate_fraction=0.04,
            debt_interest_rate_fraction=0.085,
            debt_tenor_years=10,
            ppa_escalation_rate_fraction=0.04,
            om_escalation_rate_fraction=0.0,  # costs grow with the 4% inflation above, as in the workbook
            panel_wear_fraction_per_year=panel_wear,
            zero_reference_plant_defaults=True,  # insurance is counted above; the rest suits a 100 MW plant
            one_off_costs_usd_by_year={year: replacement / len(RESERVE_YEARS) for year in RESERVE_YEARS} if replacement else {},
        )
    )
    cash = result["equity_aftertax_return_usd"]
    out = result["outputs"]
    return {
        "capex_usd": capex,
        "battery_replacement_usd": replacement,
        "npv_usd": out["project_return_aftertax_npv_usd"],
        "npv_at_10pct_usd": float(npf.npv(0.10, cash)),
        "irr_fraction": out["project_return_aftertax_irr_fraction"],
        "min_dscr": out["min_dscr"],
        "first_year_revenue_usd": sum(delivered) * strike / exchange_rate,
    }


def find_strike(passes, low: float = 1_000.0, high: float = 6_000.0) -> float:
    """The lowest strike, to 5 VND/kWh, at which ``passes(strike)`` is true."""
    if not passes(high):
        raise ValueError(f"fails even at {high} VND/kWh")
    while high - low > 5.0:
        middle = (low + high) / 2.0
        low, high = (low, middle) if passes(middle) else (middle, high)
    return high


def buyer_sensitivities(delivered: list[float], extracted: dict, strike: float) -> dict:
    load = load_saigon18_load_series(extracted)
    today = build_evn_tou_series_vnd_per_kwh(
        load_vietnam_data(), customer_type="industrial", voltage_level=TARIFF_VOLTAGE, year=2024
    )
    todays_average = sum(kw * rate for kw, rate in zip(load, today)) / sum(load)
    todays_strike = todays_average * (1.0 - STRIKE_DISCOUNT)
    after_losses = [kwh / (VOLUME_LOSS_K * DEFAULT_KPP_FACTOR) for kwh in delivered]
    return {
        "contract volume cut for grid losses (workbook)": {
            "strike_vnd_per_kwh": strike,
            **settle_buyer(after_losses, extracted, strike),
        },
        "today's EVN prices and hours, strike 5% below them": {
            "evn_average_vnd_per_kwh": todays_average,
            "strike_vnd_per_kwh": todays_strike,
            **settle_buyer(delivered, extracted, todays_strike, today),
        },
    }


def analyze_case(results: dict, extracted: dict, strike: float) -> dict:
    pv, battery = results["PV"], results.get("ElectricStorage", {})
    pv_kw, bess_kwh = float(pv["size_kw"]), float(battery.get("size_kwh") or 0.0)
    sizes = {"pv_kw": pv_kw, "bess_kw": float(battery.get("size_kw") or 0.0), "bess_kwh": bess_kwh}
    if pv_kw < 1.0:  # the solver found that no plant is worth building
        return {"sizes": sizes}
    # REopt averages panel wear over the years into its output, and the finance step applies wear year by
    # year, so go back to the first year. Exact without a battery. With one, the battery would have to
    # carry 4% more, which moves the total by less than 0.5%.
    first_year = pv["year_one_energy_produced_kwh"] / pv["annual_energy_produced_kwh"]
    load = load_saigon18_load_series(extracted)
    delivered = [min(kw * first_year, used) for kw, used in zip(delivered_energy_series(results), load)]

    def developer(at_strike: float, **changes) -> dict:
        return screen_developer(pv_kw, bess_kwh, delivered, at_strike, **changes)

    def needed(**changes) -> float:
        return find_strike(lambda s: developer(s, **changes)["npv_usd"] >= 0.0)

    def changed(**changes) -> dict:
        return {**developer(strike, **changes), "strike_needed_vnd": needed(**changes)}

    def pays_debt(at_strike: float, ratio: float) -> bool:
        return (developer(at_strike)["min_dscr"] or 0.0) >= ratio

    return {
        "sizes": sizes,
        "solar_made_kwh": pv["year_one_energy_produced_kwh"],
        "delivered_kwh": sum(delivered),
        "through_battery_kwh": first_year * sum(battery.get("storage_to_load_series_kw") or [0.0]),
        "npv_to_a_self_owner_usd": results["Financial"]["npv"],
        "buyer": settle_buyer(delivered, extracted, strike),
        "buyer_sensitivities": buyer_sensitivities(delivered, extracted, strike),
        "developer": developer(strike),
        "developer_sensitivities": {
            "no panel wear (April case)": changed(panel_wear=0.0),
            "battery replacement at 175 USD/kWh (April case)": changed(replacement_usd_per_kwh=175.0),
            **{name: changed(**extra) for name, extra in WORKBOOK_EXTRAS.items()},
            ALL_WORKBOOK: changed(**{k: v for extra in WORKBOOK_EXTRAS.values() for k, v in extra.items()}),
        },
        "developer_strike_needed_vnd": {
            "positive_npv": needed(),
            "debt_paid": find_strike(lambda s: pays_debt(s, 1.0)),
            "lender_target": find_strike(lambda s: pays_debt(s, TARGET_DSCR)),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--result-dir", type=Path, default=RESULT_DIR)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()

    extracted = json.loads(EXTRACTED.read_text(encoding="utf-8"))
    evn = load_weighted_evn_vnd_per_kwh(extracted)
    strike = evn * (1.0 - STRIKE_DISCOUNT)
    summary = {
        "published_report": PUBLISHED_REPORT,
        "exchange_rate_vnd_per_usd": EXCHANGE_RATE,
        "evn_average_vnd_per_kwh": evn,
        "strike_vnd_per_kwh": strike,
        "grid_charge_vnd_per_kwh": DEFAULT_DPPA_ADDER_VND_PER_KWH,
        "loss_factor": DEFAULT_KPP_FACTOR,
        "target_dscr": TARGET_DSCR,
        "cases": {},
    }
    for name, suffix in (("corrected", ""), ("no-minimum", "_no-minimum"), ("workbook-solar", "_no-minimum_workbook-solar")):
        path = args.result_dir / f"{SCENARIO.stem}{suffix}_results.json"
        summary["cases"][name] = analyze_case(json.loads(path.read_text(encoding="utf-8")), extracted, strike)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Written: {args.out}")


if __name__ == "__main__":
    main()
