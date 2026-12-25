"""Settlement rules, defaults and input schema that DPPA cases 2 and 3 have in common."""

from __future__ import annotations

DEFAULT_STRIKE_DISCOUNT_FRACTION = 0.05
DEFAULT_STRIKE_ESCALATION_FRACTION = 0.05
DEFAULT_DPPA_ADDER_VND_PER_KWH = 523.34
DEFAULT_KPP_FACTOR = 1.027263
DEFAULT_SETTLEMENT_QUANTITY_RULE = "min_load_and_contracted_generation"
DEFAULT_EXCESS_GENERATION_TREATMENT = "excluded_from_buyer_settlement"
DEFAULT_CONTRACT_STRUCTURE = "synthetic_financial_dppa"
DEFAULT_MARKET_PRICE_SOURCE_PRIORITY = [
    "actual_hourly_cfmp_or_fmp_series",
    "repo_proxy_hourly_series",
]


def hourly_settlement_rules() -> dict:
    return {
        "settlement_quantity_rule": DEFAULT_SETTLEMENT_QUANTITY_RULE,
        "excess_generation_treatment": DEFAULT_EXCESS_GENERATION_TREATMENT,
        "matched_quantity_formula": "min(load_kwh, contracted_generation_kwh)",
        "shortfall_quantity_formula": "max(0, load_kwh - matched_quantity_kwh)",
        "excess_quantity_formula": "max(0, contracted_generation_kwh - matched_quantity_kwh)",
        "buyer_evn_matched_payment_formula": "matched_quantity_kwh * market_reference_price_vnd_per_kwh * kpp_factor",
        "buyer_dppa_charge_formula": "matched_quantity_kwh * dppa_adder_vnd_per_kwh",
        "buyer_shortfall_payment_formula": "shortfall_quantity_kwh * evn_retail_rate_vnd_per_kwh",
        "buyer_cfd_formula": "matched_quantity_kwh * (strike_price_vnd_per_kwh - market_reference_price_vnd_per_kwh)",
        "buyer_total_payment_formula": "evn_matched_payment + dppa_charge + shortfall_payment + buyer_cfd_payment",
        "buyer_blended_cost_formula": "buyer_total_payment / total_consumed_load_kwh",
        "negative_cfd_credit_allowed": True,
    }


def fixed_settlement_parameters(strike: dict) -> dict:
    return {
        "year_one_strike_vnd_per_kwh": float(strike["year_one_strike_vnd_per_kwh"]),
        "year_one_strike_usd_per_kwh": float(strike["year_one_strike_usd_per_kwh"]),
        "strike_discount_fraction": float(strike["strike_discount_fraction"]),
        "strike_escalation_fraction": float(
            strike["default_strike_escalation_fraction"]
        ),
        "dppa_adder_vnd_per_kwh": float(DEFAULT_DPPA_ADDER_VND_PER_KWH),
        "kpp_factor": float(DEFAULT_KPP_FACTOR),
    }


def settlement_output_views() -> dict:
    return {
        "buyer_view": [
            "buyer_total_payment_vnd",
            "buyer_blended_cost_vnd_per_kwh",
            "buyer_savings_vs_evn_vnd",
            "buyer_cfd_payment_vnd",
            "buyer_shortfall_payment_vnd",
        ],
        "developer_view": [
            "developer_strike_revenue_vnd",
            "project_irr_fraction",
            "payback_years",
        ],
        "risk_view": [
            "matched_quantity_kwh",
            "shortfall_quantity_kwh",
            "excess_quantity_kwh",
            "hours_with_negative_cfd_credit",
        ],
    }


def settlement_schema(title: str, extra_properties: dict | None = None) -> dict:
    """JSON schema of one case's settlement inputs; ``extra_properties`` go before ``notes``."""
    hourly_series = {
        "type": "array",
        "minItems": 8760,
        "maxItems": 8760,
        "items": {"type": "number"},
    }
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": title,
        "type": "object",
        "required": [
            "matched_quantity_rule",
            "excess_generation_treatment",
            "load_kwh_series",
            "contracted_generation_kwh_series",
            "market_reference_price_vnd_per_kwh_series",
            "evn_retail_rate_vnd_per_kwh_series",
            "strike_price_vnd_per_kwh",
            "dppa_adder_vnd_per_kwh",
            "kpp_factor",
        ],
        "properties": {
            "settlement_quantity_rule": {
                "type": "string",
                "enum": [DEFAULT_SETTLEMENT_QUANTITY_RULE],
            },
            "matched_quantity_rule": {
                "type": "string",
                "enum": [DEFAULT_SETTLEMENT_QUANTITY_RULE],
            },
            "excess_generation_treatment": {
                "type": "string",
                "enum": [DEFAULT_EXCESS_GENERATION_TREATMENT],
            },
            "market_reference_price_type": {
                "type": "string",
                "enum": ["cfmp", "fmp", "proxy_cfmp_or_fmp"],
            },
            "load_kwh_series": hourly_series,
            "contracted_generation_kwh_series": hourly_series,
            "market_reference_price_vnd_per_kwh_series": hourly_series,
            "evn_retail_rate_vnd_per_kwh_series": hourly_series,
            "strike_price_vnd_per_kwh": {"type": "number"},
            "dppa_adder_vnd_per_kwh": {"type": "number"},
            "kpp_factor": {"type": "number"},
            **(extra_properties or {}),
            "notes": {"type": "array", "items": {"type": "string"}},
        },
    }
