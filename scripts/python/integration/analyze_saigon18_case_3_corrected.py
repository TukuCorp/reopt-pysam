"""Work out what the corrected Case 3 means for the buyer and the developer.

Reads the solves made by ``scripts/julia/solve_offline.jl`` and writes one JSON file, which
holds every number the corrected report prints.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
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
MAX_DEBT = 0.70
RESERVE_SHARES = {8: 0.3, 9: 0.3, 10: 0.3, 11: 0.1}  # Financial rows 99 and 100: money set aside for replacements
VOLUME_LOSS_K = 1.02  # the workbook settles on output / (k x Kpp)
# Where the workbook's developer model differs from the base case. Cells are on its Assumption sheet.
WORKBOOK_TAX = (0.0,) * 4 + (0.05,) * 9 + (0.10,) * 2 + (0.20,) * 5  # Financial row 131
WORKBOOK_EXTRAS = {
    "150 USD/kWp of site and other costs": {"other_capex_usd_per_kw": 150.0},  # K40 and K43
    "4 USD/kWp a year of other running costs": {"other_om_usd_per_kw": 4.0},  # K31 and K32
    "10% of the solar cost set aside for replacements": {"pv_replacement_fraction": 0.10},  # K47
    "2% of output curtailed": {"curtailment": 0.02},  # Q42
    "paid only for output left after grid losses": {"loss_divisor": VOLUME_LOSS_K * DEFAULT_KPP_FACTOR},  # Q46 and Q47
    "panels lose 2% in the second year": {"panel_wear": (0.0, *(0.02 + 0.0055 * year for year in range(19)))},  # Loss, column E
    "strike grows 5% a year, not 4%": {"strike_growth": 0.05},  # Q25
    "tax holiday, then lower rates to year 15": {"tax_by_year": WORKBOOK_TAX},
    "depreciation over 20 years, not 15": {"depreciation": "vn_sl_20yr"},  # K44
    "exchange rate 26,000 VND per USD": {"exchange_rate": 26_000.0},
    "return target 10% a year, not 8% above inflation": {"target_return": 0.10},  # K69
}
WORKBOOK_BASIS = {key: value for extra in WORKBOOK_EXTRAS.values() for key, value in extra.items()}
ALL_WORKBOOK = "all eleven together: the workbook's basis"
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
    panel_wear: float | tuple[float, ...] = PANEL_WEAR,
    other_om_usd_per_kw: float = 0.0,
    tax_by_year: tuple[float, ...] = (),
    depreciation: str = "vn_sl_15yr",
    pv_replacement_fraction: float = 0.0,
    curtailment: float = 0.0,
    loss_divisor: float = 1.0,
    strike_growth: float = 0.04,
    target_return: float | None = None,
    debt_fraction: float = MAX_DEBT,
) -> dict:
    """The developer's returns when the strike is its only income.

    ``target_return`` is a yearly rate before inflation; without it the NPV uses 8% above 4% inflation.
    """
    capex = pv_kw * (PV_USD_PER_KW + other_capex_usd_per_kw) + bess_kwh * BESS_USD_PER_KWH
    replacement = bess_kwh * replacement_usd_per_kwh + pv_kw * PV_USD_PER_KW * pv_replacement_fraction
    paid_share = (1.0 - curtailment) / loss_divisor
    delivered = [kwh * paid_share for kwh in delivered]
    result = run_single_owner_model(
        build_single_owner_inputs(
            system_capacity_kw=pv_kw,
            generation_profile_kw=delivered,
            annual_generation_kwh=sum(delivered),
            installed_cost_usd=capex,
            fixed_om_usd_per_year=pv_kw * (PV_OM_USD_PER_KW + other_om_usd_per_kw) + bess_kwh * BESS_OM_USD_PER_KWH + capex * INSURANCE_FRACTION,
            ppa_price_input_usd_per_kwh=strike / exchange_rate,
            analysis_years=20,
            debt_fraction=debt_fraction,
            owner_tax_rate_fraction=0.20,
            owner_tax_rate_by_year=tax_by_year,
            depreciation_schedule=depreciation,
            owner_discount_rate_fraction=0.08,
            inflation_rate_fraction=0.04,
            debt_interest_rate_fraction=0.085,
            debt_tenor_years=10,
            ppa_escalation_rate_fraction=strike_growth,
            om_escalation_rate_fraction=0.0,  # costs grow with the 4% inflation above, as in the workbook
            panel_wear_fraction_per_year=panel_wear,
            zero_reference_plant_defaults=True,  # insurance is counted above; the rest suits a 100 MW plant
            one_off_costs_usd_by_year={year: replacement * share for year, share in RESERVE_SHARES.items()} if replacement else {},
        )
    )
    cash = result["equity_aftertax_return_usd"]
    out = result["outputs"]
    return {
        "capex_usd": capex,
        "replacement_usd": replacement,
        "npv_usd": out["project_return_aftertax_npv_usd"] if target_return is None else float(npf.npv(target_return, cash)),
        "irr_fraction": out["project_return_aftertax_irr_fraction"],
        "min_dscr": out["min_dscr"],
        "first_year_revenue_usd": sum(delivered) * strike / exchange_rate,
    }


def npv_with_safe_debt(pv_kw: float, bess_kwh: float, delivered: list[float], strike: float, **changes) -> float:
    """The developer's NPV with 70% debt, or less where the lender's test needs it, as the workbook sizes it."""
    full = screen_developer(pv_kw, bess_kwh, delivered, strike, **changes)
    cover = full["min_dscr"] or 0.0
    if cover >= TARGET_DSCR:
        return full["npv_usd"]
    # Debt cover is cash before debt over the payment, so it rises as the debt falls.
    safe = MAX_DEBT * max(cover, 0.0) / TARGET_DSCR
    return screen_developer(pv_kw, bess_kwh, delivered, strike, debt_fraction=safe, **changes)["npv_usd"]


def find_strike(margin, low: float = 1_000.0, high: float = 6_000.0) -> float:
    """The lowest strike, to 1 VND/kWh, at which ``margin(strike)`` is not negative. ``margin`` must rise with the strike."""
    at_low, at_high = margin(low), margin(high)
    if at_high < 0.0:
        raise ValueError(f"fails even at {high} VND/kWh")
    if at_low >= 0.0:
        return low
    while high - low > 1.0:
        # Margins are close to straight lines, so aim at where the line crosses zero and try both sides.
        guess = low + (high - low) * at_low / (at_low - at_high)
        for strike in (guess - 0.45, guess + 0.45):
            if low < strike < high:
                value = margin(strike)
                if value < 0.0:
                    low, at_low = strike, value
                else:
                    high, at_high = strike, value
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
        return find_strike(lambda s: npv_with_safe_debt(pv_kw, bess_kwh, delivered, s, **changes))

    def changed(**changes) -> dict:
        return {**developer(strike, **changes), "strike_needed_vnd": needed(**changes)}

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
            ALL_WORKBOOK: changed(**WORKBOOK_BASIS),
        },
        "developer_strike_needed_vnd": {
            "developer_and_lender": needed(),
            "developer_with_full_debt": find_strike(lambda s: developer(s)["npv_usd"]),
            "debt_paid": find_strike(lambda s: (developer(s)["min_dscr"] or 0.0) - 1.0),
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
    solves = {"corrected": "", "no-minimum": "_no-minimum", "workbook-solar": "_no-minimum_workbook-solar"}
    with ProcessPoolExecutor(max_workers=len(solves)) as pool:
        running = {
            name: pool.submit(
                analyze_case,
                json.loads((args.result_dir / f"{SCENARIO.stem}{suffix}_results.json").read_text(encoding="utf-8")),
                extracted,
                strike,
            )
            for name, suffix in solves.items()
        }
        summary["cases"] = {name: job.result() for name, job in running.items()}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Written: {args.out}")


if __name__ == "__main__":
    main()
