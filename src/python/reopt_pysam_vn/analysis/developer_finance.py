"""General developer-side Single Owner finance screen and strike search.

Owned by ``reopt_pysam_vn.analysis`` so every offsite deal runs the same
developer finance, lender-safe debt sizing, and continuous strike search
without bespoke per-case pipelines.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy_financial as npf

from reopt_pysam_vn.pysam.single_owner import build_single_owner_inputs, run_single_owner_model

__all__ = [
    "DeveloperFinanceSpec",
    "find_strike",
    "npv_with_safe_debt",
    "run_developer_finance",
    "screen_developer",
]

_REQUIRED_SPEC_FIELDS = (
    "pv_usd_per_kw",
    "bess_usd_per_kwh",
    "bess_replacement_usd_per_kwh",
    "pv_om_usd_per_kw",
    "bess_om_usd_per_kwh",
    "insurance_fraction",
    "exchange_rate_vnd_per_usd",
    "analysis_years",
    "debt_fraction",
    "target_dscr",
    "owner_tax_rate_fraction",
    "depreciation_schedule",
    "owner_discount_rate_fraction",
    "inflation_rate_fraction",
    "debt_interest_rate_fraction",
    "debt_tenor_years",
    "strike_growth_fraction",
    "om_escalation_rate_fraction",
    "panel_wear_fraction_per_year",
    "zero_reference_plant_defaults",
)


def _coerce_panel_wear(raw: Any) -> float | tuple[float, ...]:
    if isinstance(raw, Sequence) and not isinstance(raw, (str, bytes)):
        return tuple(float(v) for v in raw)
    return float(raw)


def _coerce_reserve_shares(raw: Any) -> dict[int, float]:
    if raw is None:
        return {}
    if not isinstance(raw, Mapping):
        raise TypeError(f"reserve_shares must be a mapping, got {type(raw).__name__}")
    return {int(year): float(share) for year, share in raw.items()}


def normalize_developer_changes(changes: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize JSON-decoded developer sensitivity overrides to typed Python values."""
    normalized: dict[str, Any] = {}
    for key, value in changes.items():
        if key == "panel_wear":
            normalized[key] = _coerce_panel_wear(value)
        elif key == "tax_by_year":
            normalized[key] = tuple(float(v) for v in value)
        else:
            normalized[key] = value
    return normalized


@dataclass(frozen=True)
class DeveloperFinanceSpec:
    """Explicit developer-side finance inputs for the Single Owner screen."""

    pv_usd_per_kw: float
    bess_usd_per_kwh: float
    bess_replacement_usd_per_kwh: float
    pv_om_usd_per_kw: float
    bess_om_usd_per_kwh: float
    insurance_fraction: float
    exchange_rate_vnd_per_usd: float
    analysis_years: int
    debt_fraction: float
    target_dscr: float
    owner_tax_rate_fraction: float
    depreciation_schedule: str
    owner_discount_rate_fraction: float
    inflation_rate_fraction: float
    debt_interest_rate_fraction: float
    debt_tenor_years: int
    strike_growth_fraction: float
    om_escalation_rate_fraction: float
    panel_wear_fraction_per_year: float | tuple[float, ...]
    zero_reference_plant_defaults: bool
    reserve_shares: dict[int, float]

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DeveloperFinanceSpec:
        missing = [field for field in _REQUIRED_SPEC_FIELDS if field not in data or data[field] is None]
        if missing:
            raise ValueError(
                "DeveloperFinanceSpec missing required finance field(s): " + ", ".join(missing)
            )
        return cls(
            pv_usd_per_kw=float(data["pv_usd_per_kw"]),
            bess_usd_per_kwh=float(data["bess_usd_per_kwh"]),
            bess_replacement_usd_per_kwh=float(data["bess_replacement_usd_per_kwh"]),
            pv_om_usd_per_kw=float(data["pv_om_usd_per_kw"]),
            bess_om_usd_per_kwh=float(data["bess_om_usd_per_kwh"]),
            insurance_fraction=float(data["insurance_fraction"]),
            exchange_rate_vnd_per_usd=float(data["exchange_rate_vnd_per_usd"]),
            analysis_years=int(data["analysis_years"]),
            debt_fraction=float(data["debt_fraction"]),
            target_dscr=float(data["target_dscr"]),
            owner_tax_rate_fraction=float(data["owner_tax_rate_fraction"]),
            depreciation_schedule=str(data["depreciation_schedule"]),
            owner_discount_rate_fraction=float(data["owner_discount_rate_fraction"]),
            inflation_rate_fraction=float(data["inflation_rate_fraction"]),
            debt_interest_rate_fraction=float(data["debt_interest_rate_fraction"]),
            debt_tenor_years=int(data["debt_tenor_years"]),
            strike_growth_fraction=float(data["strike_growth_fraction"]),
            om_escalation_rate_fraction=float(data["om_escalation_rate_fraction"]),
            panel_wear_fraction_per_year=_coerce_panel_wear(data["panel_wear_fraction_per_year"]),
            zero_reference_plant_defaults=bool(data["zero_reference_plant_defaults"]),
            reserve_shares=_coerce_reserve_shares(data.get("reserve_shares")),
        )


def screen_developer(
    pv_kw: float,
    bess_kwh: float,
    delivered: list[float],
    strike: float,
    spec: DeveloperFinanceSpec,
    *,
    exchange_rate: float | None = None,
    replacement_usd_per_kwh: float | None = None,
    other_capex_usd_per_kw: float = 0.0,
    panel_wear: float | tuple[float, ...] | None = None,
    other_om_usd_per_kw: float = 0.0,
    tax_by_year: tuple[float, ...] = (),
    depreciation: str | None = None,
    pv_replacement_fraction: float = 0.0,
    curtailment: float = 0.0,
    loss_divisor: float = 1.0,
    strike_growth: float | None = None,
    target_return: float | None = None,
    debt_fraction: float | None = None,
) -> dict[str, Any]:
    """The developer's returns when the strike is its only income.

    ``target_return`` is a yearly nominal rate; without it the NPV uses SAM's
    after-tax real discount rate above inflation.
    """
    fx = spec.exchange_rate_vnd_per_usd if exchange_rate is None else float(exchange_rate)
    rep_per_kwh = (
        spec.bess_replacement_usd_per_kwh
        if replacement_usd_per_kwh is None
        else float(replacement_usd_per_kwh)
    )
    wear = spec.panel_wear_fraction_per_year if panel_wear is None else panel_wear
    depr = spec.depreciation_schedule if depreciation is None else depreciation
    growth = spec.strike_growth_fraction if strike_growth is None else float(strike_growth)
    debt = spec.debt_fraction if debt_fraction is None else float(debt_fraction)

    capex = pv_kw * (spec.pv_usd_per_kw + other_capex_usd_per_kw) + bess_kwh * spec.bess_usd_per_kwh
    replacement = bess_kwh * rep_per_kwh + pv_kw * spec.pv_usd_per_kw * pv_replacement_fraction
    paid_share = (1.0 - curtailment) / loss_divisor
    paid_delivered = [kwh * paid_share for kwh in delivered]
    fixed_om = (
        pv_kw * (spec.pv_om_usd_per_kw + other_om_usd_per_kw)
        + bess_kwh * spec.bess_om_usd_per_kwh
        + capex * spec.insurance_fraction
    )
    one_off = (
        {year: replacement * share for year, share in spec.reserve_shares.items()}
        if replacement and spec.reserve_shares
        else {}
    )
    result = run_single_owner_model(
        build_single_owner_inputs(
            system_capacity_kw=pv_kw,
            generation_profile_kw=paid_delivered,
            annual_generation_kwh=sum(paid_delivered),
            installed_cost_usd=capex,
            fixed_om_usd_per_year=fixed_om,
            ppa_price_input_usd_per_kwh=strike / fx,
            analysis_years=spec.analysis_years,
            debt_fraction=debt,
            owner_tax_rate_fraction=spec.owner_tax_rate_fraction,
            owner_tax_rate_by_year=tax_by_year,
            depreciation_schedule=depr,
            owner_discount_rate_fraction=spec.owner_discount_rate_fraction,
            inflation_rate_fraction=spec.inflation_rate_fraction,
            debt_interest_rate_fraction=spec.debt_interest_rate_fraction,
            debt_tenor_years=spec.debt_tenor_years,
            ppa_escalation_rate_fraction=growth,
            om_escalation_rate_fraction=spec.om_escalation_rate_fraction,
            panel_wear_fraction_per_year=wear,
            zero_reference_plant_defaults=spec.zero_reference_plant_defaults,
            one_off_costs_usd_by_year=one_off,
        )
    )
    cash = result["equity_aftertax_return_usd"]
    out = result["outputs"]
    return {
        "capex_usd": capex,
        "replacement_usd": replacement,
        "npv_usd": (
            out["project_return_aftertax_npv_usd"]
            if target_return is None
            else float(npf.npv(target_return, cash))
        ),
        "irr_fraction": out["project_return_aftertax_irr_fraction"],
        "min_dscr": out["min_dscr"],
        "first_year_revenue_usd": sum(paid_delivered) * strike / fx,
    }


def npv_with_safe_debt(
    pv_kw: float,
    bess_kwh: float,
    delivered: list[float],
    strike: float,
    spec: DeveloperFinanceSpec,
    *,
    screen_fn: Callable[..., dict[str, Any]] | None = None,
    **changes: Any,
) -> float:
    """Developer NPV at full debt, or scaled down when the lender's DSCR test binds."""
    run_screen = screen_developer if screen_fn is None else screen_fn
    full = run_screen(pv_kw, bess_kwh, delivered, strike, spec, **changes)
    cover = full["min_dscr"] or 0.0
    if cover >= spec.target_dscr:
        return float(full["npv_usd"])
    safe = spec.debt_fraction * max(cover, 0.0) / spec.target_dscr
    return float(run_screen(pv_kw, bess_kwh, delivered, strike, spec, debt_fraction=safe, **changes)["npv_usd"])


def find_strike(margin: Callable[[float], float], low: float = 1_000.0, high: float = 6_000.0) -> float:
    """Lowest strike, to 1 VND/kWh, where ``margin(strike) >= 0``. ``margin`` must rise with strike."""
    at_low, at_high = margin(low), margin(high)
    if at_high < 0.0:
        raise ValueError(f"fails even at {high} VND/kWh")
    if at_low >= 0.0:
        return low
    while high - low > 1.0:
        guess = low + (high - low) * at_low / (at_low - at_high)
        for strike in (guess - 0.45, guess + 0.45):
            if low < strike < high:
                value = margin(strike)
                if value < 0.0:
                    low, at_low = strike, value
                else:
                    high, at_high = strike, value
    return high


def run_developer_finance(
    pv_kw: float,
    bess_kwh: float,
    delivered: list[float],
    strike: float,
    spec: DeveloperFinanceSpec,
    *,
    sensitivities: Mapping[str, Mapping[str, Any]] | None = None,
    strike_low: float = 1_000.0,
    strike_high: float = 6_000.0,
) -> dict[str, Any]:
    """Run base developer finance, lender-safe strike search, and named sensitivities."""

    def _dev(at_strike: float, **changes: Any) -> dict[str, Any]:
        return screen_developer(pv_kw, bess_kwh, delivered, at_strike, spec, **changes)

    def _needed(**changes: Any) -> float:
        return find_strike(
            lambda s: npv_with_safe_debt(pv_kw, bess_kwh, delivered, s, spec, **changes),
            low=strike_low,
            high=strike_high,
        )

    dev_sensitivities: dict[str, dict[str, Any]] = {}
    for name, raw_changes in (sensitivities or {}).items():
        changes = normalize_developer_changes(raw_changes)
        dev_sensitivities[name] = {
            **_dev(strike, **changes),
            "strike_needed_vnd": _needed(**changes),
        }

    return {
        "developer": _dev(strike),
        "developer_sensitivities": dev_sensitivities,
        "developer_strike_needed_vnd": {
            "developer_and_lender": _needed(),
            "developer_with_full_debt": find_strike(
                lambda s: float(_dev(s)["npv_usd"]),
                low=strike_low,
                high=strike_high,
            ),
            "debt_paid": find_strike(
                lambda s: float(_dev(s)["min_dscr"] or 0.0) - 1.0,
                low=strike_low,
                high=strike_high,
            ),
        },
    }
