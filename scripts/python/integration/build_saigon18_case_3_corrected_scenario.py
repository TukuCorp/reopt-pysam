"""Build the corrected Saigon18 DPPA Case 3 scenario.

The April solve mixed a tariff in VND with equipment in USD, so every size ran to its upper
limit, and it left out the battery's energy cost. This keeps the April site, load, limits and
solar profile, puts all money in USD and charges the battery's full cost.

    python scripts/python/integration/build_saigon18_case_3_corrected_scenario.py
    julia +lts --project=legacy/julia scripts/julia/solve_offline.jl <scenario.json> <results.json>
"""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from pathlib import Path

from reopt_pysam_vn.reopt.preprocess import build_tou_series_from_rates, load_vietnam_data

REPO_ROOT = Path(__file__).resolve().parents[3]
CASE_DIR = REPO_ROOT / "scenarios" / "case_studies" / "saigon18"
APRIL_SCENARIO = CASE_DIR / "2026-04-21_saigon18_dppa-case-3_bounded-opt_tou.json"
APRIL_SOLVE = (
    REPO_ROOT / "artifacts" / "results" / "saigon18" / "2026-04-21_saigon18_dppa-case-3_bounded-opt_tou_reopt-results.json"
)
EXTRACTED = REPO_ROOT / "data" / "interim" / "saigon18" / "2026-03-20_saigon18_extracted_inputs.json"
SCENARIO = CASE_DIR / "2026-12-26_saigon18_dppa-case-3_corrected.json"
VARIANT_DIR = REPO_ROOT / "scenarios" / "generated" / "saigon18"

EXCHANGE_RATE = 25_450.0  # VND per USD: the Saigon18 contract basis, as in the April case

# From the project workbook (2026-01-29_saigon18_excel_model_v2.xlsm).
BESS_USD_PER_KWH = 200.0  # Assumption K42: all-in, so nothing extra per kW
BESS_REPLACEMENT_USD_PER_KWH = 120.0  # Financial row 101: 7.92 M USD set aside for 66 MWh, years 7 to 10
BESS_REPLACEMENT_YEAR = 10
BESS_OM_USD_PER_KWH = 2.0  # Financial row 107
PV_OM_USD_PER_KW = 6.0  # Financial row 106
INSURANCE_FRACTION = 0.0025  # Financial rows 108 and 109


def build_scenario(april: dict, extracted: dict, pv_factor: list[float]) -> dict:
    """The April scenario with one currency and the battery's full cost."""
    scenario = deepcopy(april)
    for key in ("_market_series", "_strike", "_tariff_branch"):
        scenario.pop(key, None)
    scenario["_meta"] = {
        "case": "DPPA Case 3, corrected",
        "currency": "USD",
        "exchange_rate_vnd_per_usd": EXCHANGE_RATE,
        "replaces": APRIL_SCENARIO.name,
    }
    assumptions = extracted["assumptions"]
    tou_rates = build_tou_series_from_rates(
        load_vietnam_data(),
        peak_vnd_per_kwh=float(assumptions["tariff_peak_vnd_per_kwh"]),
        standard_vnd_per_kwh=float(assumptions["tariff_standard_vnd_per_kwh"]),
        offpeak_vnd_per_kwh=float(assumptions["tariff_offpeak_vnd_per_kwh"]),
        regime_id="decision_14_2025_legacy",
        year=int(extracted.get("data_year") or 2024),
    )
    scenario["ElectricTariff"] = {
        "urdb_label": "",
        "blended_annual_energy_rate": 0,
        "tou_energy_rates_per_kwh": [round(rate / EXCHANGE_RATE, 8) for rate in tou_rates],
    }
    pv = scenario["PV"]
    pv["om_cost_per_kw"] = PV_OM_USD_PER_KW + INSURANCE_FRACTION * pv["installed_cost_per_kw"]
    pv["production_factor_series"] = [round(float(v), 6) for v in pv_factor]
    scenario["ElectricStorage"].update(
        installed_cost_per_kw=0.0,
        installed_cost_per_kwh=BESS_USD_PER_KWH,
        replace_cost_per_kw=0.0,
        replace_cost_per_kwh=BESS_REPLACEMENT_USD_PER_KWH,
        battery_replacement_year=BESS_REPLACEMENT_YEAR,
        om_cost_fraction_of_installed_cost=BESS_OM_USD_PER_KWH / BESS_USD_PER_KWH + INSURANCE_FRACTION,
    )
    # REopt looks up any of these on the web when they are missing. None affects size or cost.
    scenario["ElectricUtility"] = {
        "emissions_factor_series_lb_CO2_per_kwh": 0.0,
        "emissions_factor_series_lb_NOx_per_kwh": 0.0,
        "emissions_factor_series_lb_SO2_per_kwh": 0.0,
        "emissions_factor_series_lb_PM25_per_kwh": 0.0,
        "renewable_energy_fraction_series": [0.0],  # REopt accepts only a list here
    }
    return scenario


def build_variants(scenario: dict, workbook_pv_factor: list[float]) -> dict[str, dict]:
    """The questions a reader asks next: is a battery worth it, and what if the site is sunnier?"""
    free = deepcopy(scenario)
    free["PV"]["min_kw"] = 0.0
    free["ElectricStorage"].update(min_kw=0.0, min_kwh=0.0)
    sunnier = deepcopy(free)
    sunnier["PV"]["production_factor_series"] = [round(float(v), 6) for v in workbook_pv_factor]
    return {"no-minimum": free, "no-minimum_workbook-solar": sunnier}


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Written: {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=SCENARIO)
    parser.add_argument("--variant-dir", type=Path, default=VARIANT_DIR)
    args = parser.parse_args()

    april = json.loads(APRIL_SCENARIO.read_text(encoding="utf-8"))
    extracted = json.loads(EXTRACTED.read_text(encoding="utf-8"))
    if APRIL_SOLVE.exists():
        pv_factor = json.loads(APRIL_SOLVE.read_text(encoding="utf-8"))["PV"]["production_factor_series"]
    else:  # The solve is not in git, but the corrected scenario that is carries its solar profile.
        pv_factor = json.loads(SCENARIO.read_text(encoding="utf-8"))["PV"]["production_factor_series"]
    scenario = build_scenario(april, extracted, pv_factor)
    _write(args.out, scenario)
    for name, variant in build_variants(scenario, extracted["pv_production_factor_series"]).items():
        _write(args.variant_dir / f"{args.out.stem}_{name}.json", variant)


if __name__ == "__main__":
    main()
