"""Work out what the corrected Case 3 means for the buyer and the developer.

Drives ``reopt_pysam_vn.analysis.run_offsite_dppa`` using the tracked deal config
at ``scenarios/case_studies/saigon18/dppa_case_3_deal_config.json`` and writes
one JSON file holding every number the corrected report prints.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from pathlib import Path
from typing import Any

from reopt_pysam_vn.analysis import DealConfig, run_offsite_dppa
from reopt_pysam_vn.analysis.developer_finance import (
    DeveloperFinanceSpec,
    find_strike,
    normalize_developer_changes,
)
from reopt_pysam_vn.analysis.developer_finance import (
    npv_with_safe_debt as _npv_with_safe_debt,
)
from reopt_pysam_vn.analysis.developer_finance import (
    screen_developer as _screen_developer,
)
from reopt_pysam_vn.common.series import pad_to_8760
from reopt_pysam_vn.reopt.preprocess import build_tou_series_from_rates, load_vietnam_data

from scripts.python.integration.build_saigon18_case_3_corrected_scenario import (
    CASE_DIR,
    EXTRACTED,
    REPO_ROOT,
    SCENARIO,
)

DEAL_CONFIG_PATH = CASE_DIR / "dppa_case_3_deal_config.json"
RESULT_DIR = REPO_ROOT / "artifacts" / "results" / "saigon18"
OUT = REPO_ROOT / "reports" / "2026-12-26-dppa-case-3-corrected.json"
PUBLISHED_REPORT = "reports/archive/2026-04/2026-04-21-dppa-case-3-final.html"
ALL_WORKBOOK = "all eleven together: the workbook's basis"


def load_case_3_deal_config() -> DealConfig:
    return DealConfig.from_dict(json.loads(DEAL_CONFIG_PATH.read_text(encoding="utf-8-sig")))


_BASE_DEAL = load_case_3_deal_config()
_BASE_SPEC = DeveloperFinanceSpec.from_dict(_BASE_DEAL.finance)
EXCHANGE_RATE = _BASE_SPEC.exchange_rate_vnd_per_usd
STRIKE_DISCOUNT = float(_BASE_DEAL.contract["strike_discount_fraction"])
TARGET_DSCR = _BASE_SPEC.target_dscr
_APRIL_SENSITIVITY_NAMES = {
    "no panel wear (April case)",
    "battery replacement at 175 USD/kWh (April case)",
    ALL_WORKBOOK,
}
WORKBOOK_EXTRAS: dict[str, dict[str, Any]] = {
    name: normalize_developer_changes(changes)
    for name, changes in _BASE_DEAL.finance["developer_sensitivities"].items()
    if name not in _APRIL_SENSITIVITY_NAMES
}
WORKBOOK_BASIS: dict[str, Any] = {
    key: value for extra in WORKBOOK_EXTRAS.values() for key, value in extra.items()
}


def load_saigon18_load_series(extracted: dict[str, Any]) -> list[float]:
    return pad_to_8760(extracted["loads_kw"])


def settle_buyer(
    delivered: list[float],
    extracted: dict[str, Any],
    strike: float,
    tariff: list[float] | None = None,
) -> dict[str, Any]:
    """The factory's yearly bill under the contract, routed through ``run_offsite_dppa``."""
    deal_dict = deepcopy(_BASE_DEAL.to_dict())
    deal_dict["contract"]["strike_vnd_per_kwh"] = float(strike)
    deal_dict["contract"]["buyer_sensitivities"] = []
    deal_dict["plant"].pop("generation_source", None)
    deal_dict["plant"]["undo_reopt_degradation"] = False
    payload = dict(extracted)
    if tariff is not None:
        payload["evn_tariff"] = {"tou_energy_rates_vnd_per_kwh": list(tariff)}
    payload["generation_kw"] = pad_to_8760(delivered)
    result = run_offsite_dppa(
        DealConfig.from_dict(deal_dict),
        extracted=payload,
        run_developer=False,
    )
    return dict(result.base_settlement["buyer"])


def screen_developer(
    pv_kw: float,
    bess_kwh: float,
    delivered: list[float],
    strike: float,
    **changes: Any,
) -> dict[str, Any]:
    """Single Owner developer screen using Case 3's deal finance spec."""
    return _screen_developer(pv_kw, bess_kwh, delivered, strike, _BASE_SPEC, **changes)


def npv_with_safe_debt(
    pv_kw: float,
    bess_kwh: float,
    delivered: list[float],
    strike: float,
    **changes: Any,
) -> float:
    """Developer NPV at full debt, or scaled down when the lender's DSCR test binds."""
    return _npv_with_safe_debt(
        pv_kw,
        bess_kwh,
        delivered,
        strike,
        _BASE_SPEC,
        screen_fn=lambda pv, bess, gen, s, _spec, **kw: screen_developer(pv, bess, gen, s, **kw),
        **changes,
    )


def analyze_case(results: dict[str, Any], extracted: dict[str, Any], strike: float) -> dict[str, Any]:
    """Run corrected Case 3 analysis for one REopt solve through ``run_offsite_dppa``."""
    deal_dict = deepcopy(_BASE_DEAL.to_dict())
    deal_dict["contract"]["strike_vnd_per_kwh"] = float(strike)
    result = run_offsite_dppa(
        DealConfig.from_dict(deal_dict),
        extracted=extracted,
        results=results,
        run_developer=True,
    )
    return dict(result.raw["case_summary"])


def _weighted_evn_from_extracted(extracted: dict[str, Any]) -> float:
    assumptions = extracted["assumptions"]
    tou = build_tou_series_from_rates(
        load_vietnam_data(),
        peak_vnd_per_kwh=float(assumptions["tariff_peak_vnd_per_kwh"]),
        standard_vnd_per_kwh=float(assumptions["tariff_standard_vnd_per_kwh"]),
        offpeak_vnd_per_kwh=float(assumptions["tariff_offpeak_vnd_per_kwh"]),
        regime_id=str(_BASE_DEAL.contract["tariff_regime_id"]),
        year=int(extracted["data_year"]),
    )
    load = load_saigon18_load_series(extracted)
    return sum(r * kw for r, kw in zip(tou, load)) / sum(load)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--result-dir", type=Path, default=RESULT_DIR)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()

    extracted = json.loads(EXTRACTED.read_text(encoding="utf-8"))
    evn = _weighted_evn_from_extracted(extracted)
    strike = evn * (1.0 - STRIKE_DISCOUNT)
    summary = {
        "published_report": PUBLISHED_REPORT,
        "exchange_rate_vnd_per_usd": EXCHANGE_RATE,
        "evn_average_vnd_per_kwh": evn,
        "strike_vnd_per_kwh": strike,
        "grid_charge_vnd_per_kwh": float(_BASE_DEAL.contract["dppa_adder_vnd_per_kwh"]),
        "loss_factor": 1.0 + float(_BASE_DEAL.contract["kpp_pct"]) / 100.0,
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


__all__ = [
    "ALL_WORKBOOK",
    "DEAL_CONFIG_PATH",
    "EXCHANGE_RATE",
    "OUT",
    "PUBLISHED_REPORT",
    "STRIKE_DISCOUNT",
    "TARGET_DSCR",
    "WORKBOOK_BASIS",
    "WORKBOOK_EXTRAS",
    "analyze_case",
    "find_strike",
    "load_case_3_deal_config",
    "load_saigon18_load_series",
    "main",
    "npv_with_safe_debt",
    "screen_developer",
    "settle_buyer",
]

if __name__ == "__main__":
    main()
