"""DPPA Case 2, phases A and B: the case definition, assumptions, settlement design and edge cases."""

from __future__ import annotations

from reopt_pysam_vn.integration.dppa_settlement_design import (
    DEFAULT_CONTRACT_STRUCTURE,
    DEFAULT_DPPA_ADDER_VND_PER_KWH,
    DEFAULT_EXCESS_GENERATION_TREATMENT,
    DEFAULT_KPP_FACTOR,
    DEFAULT_MARKET_PRICE_SOURCE_PRIORITY,
    DEFAULT_SETTLEMENT_QUANTITY_RULE,
    DEFAULT_STRIKE_DISCOUNT_FRACTION,
    DEFAULT_STRIKE_ESCALATION_FRACTION,
    fixed_settlement_parameters,
    hourly_settlement_rules,
    settlement_output_views,
    settlement_schema,
)
from reopt_pysam_vn.integration.settlement import (
    resolve_strike_weighted_discount as _resolve_strike_weighted_discount,
)


def _strike_usd_per_kwh(
    extracted: dict,
    strike_discount_fraction: float = DEFAULT_STRIKE_DISCOUNT_FRACTION,
) -> float:
    weighted_usd = float(extracted["benchmark"]["weighted_evn_price_usd_per_kwh"])
    return weighted_usd * (1.0 - float(strike_discount_fraction))


def build_dppa_case_2_phase_a_definition(extracted: dict) -> dict:
    strike_vnd = _resolve_strike_weighted_discount(
        float(extracted["benchmark"]["weighted_evn_price_vnd_per_kwh"])
    )
    strike_usd = _strike_usd_per_kwh(extracted)
    return {
        "model": "Ninhsim DPPA Case 2 Phase A Definition",
        "status": "agreed_user_reviewed",
        "case_identity": {
            "scenario_family": "DPPA Case 2",
            "slug": "ninhsim_dppa_case_2",
            "contract_structure": DEFAULT_CONTRACT_STRUCTURE,
            "project_basis": "ninhsim_8760_load_reuse",
            "customer_priority": "customer_best_interest_first",
            "main_business_questions": [
                "buyer_all_in_cost_vs_evn",
                "developer_finance_at_negotiated_strike",
                "contract_shape_risk_minimization",
            ],
        },
        "site_load_basis": {
            "site": dict(extracted["site"]),
            "annual_load_kwh": float(extracted["benchmark"]["annual_load_kwh"]),
            "annual_load_gwh": float(extracted["benchmark"]["annual_load_gwh"]),
            "load_profile_source": extracted.get("source_load_path"),
            "tariff_source": extracted.get("source_tariff_path"),
        },
        "strike_basis": {
            "anchor": "weighted_evn_tariff_discount",
            "strike_discount_fraction": float(DEFAULT_STRIKE_DISCOUNT_FRACTION),
            "weighted_evn_price_vnd_per_kwh": float(
                extracted["benchmark"]["weighted_evn_price_vnd_per_kwh"]
            ),
            "weighted_evn_price_usd_per_kwh": float(
                extracted["benchmark"]["weighted_evn_price_usd_per_kwh"]
            ),
            "year_one_strike_vnd_per_kwh": strike_vnd,
            "year_one_strike_usd_per_kwh": strike_usd,
            "strike_escalation_basis": "matches_case_financial_electricity_escalation",
            "default_strike_escalation_fraction": float(
                DEFAULT_STRIKE_ESCALATION_FRACTION
            ),
        },
        "physical_scope": {
            "technologies_in_scope": ["PV", "ElectricStorage", "ElectricUtility"],
            "technologies_out_of_scope": ["Wind", "Generator", "Resilience"],
            "battery_requirement": "reopt_may_optimize_storage_away",
            "export_posture": "reported_separately_not_settled_to_buyer",
        },
        "decision_metrics": {
            "primary_metrics": [
                "buyer_savings_vs_evn",
                "project_irr",
                "payback_years",
            ],
            "secondary_metrics": [
                "matched_renewable_delivery",
                "developer_finance_review",
                "contract_shape_risk",
            ],
        },
    }


def build_dppa_case_2_assumptions_register(extracted: dict) -> dict:
    strike_vnd = _resolve_strike_weighted_discount(
        float(extracted["benchmark"]["weighted_evn_price_vnd_per_kwh"])
    )
    return {
        "model": "Ninhsim DPPA Case 2 Phase A Assumptions Register",
        "status": "agreed_user_reviewed",
        "questions": {
            "business_questions": {
                "selected_answer": "buyer_cost_developer_finance_and_contract_risk",
                "summary": [
                    "Can a synthetic DPPA lower buyer all-in cost versus EVN?",
                    "Can a synthetic DPPA work for developer at one negotiated strike?",
                    "What contract shape minimizes buyer excess-settlement risk?",
                ],
            },
            "contract_structure": {
                "selected_answer": DEFAULT_CONTRACT_STRUCTURE,
                "summary": "Synthetic / financial DPPA is the only structure in scope for Case 2.",
            },
            "settlement_quantity_rule": {
                "selected_answer": DEFAULT_SETTLEMENT_QUANTITY_RULE,
                "summary": "Match quantity equals min(load, contracted generation) in each interval.",
            },
            "excess_generation_treatment": {
                "selected_answer": DEFAULT_EXCESS_GENERATION_TREATMENT,
                "summary": "Excess generation is reported separately and excluded from buyer settlement.",
            },
            "strike_treatment": {
                "selected_answer": "five_percent_below_weighted_evn_with_escalation",
                "summary": (
                    f"Year-one strike anchors at {strike_vnd:.6f} VND/kWh, or 5% below the current Ninhsim weighted EVN tariff, with escalation logic retained."
                ),
            },
            "adder_and_kpp": {
                "selected_answer": "fixed_dppa_adder_and_fixed_kpp",
                "summary": (
                    f"Use fixed DPPA adder {DEFAULT_DPPA_ADDER_VND_PER_KWH:.2f} VND/kWh and fixed KPP {DEFAULT_KPP_FACTOR:.6f} in the first pass."
                ),
            },
            "market_price_source": {
                "selected_answer": "actual_fmp_cfmp_if_available_else_proxy",
                "summary": "Prefer actual hourly FMP/CFMP series; fall back to a proxy series from repo data only if no trusted actual series is available.",
            },
            "battery_requirement": {
                "selected_answer": "allow_reopt_to_optimize_storage_away",
                "summary": "Battery is optional; PV-only remains a valid outcome if REopt does not select storage.",
            },
            "reopt_objective": {
                "selected_answer": "minimum_buyer_cost_plus_maximum_matched_renewable_delivery",
                "summary": "Physical solve should favor minimum buyer cost under physical constraints while maximizing matched renewable delivery.",
            },
            "pysam_scope": {
                "selected_answer": "full_buyer_plus_developer_workflow_in_one_pass",
                "summary": "The first implementation pass should include PySAM rather than deferring developer-side validation.",
            },
            "pass_fail_metrics": {
                "selected_answer": "buyer_savings_project_irr_payback_years",
                "summary": "Primary pass/fail metrics are buyer savings, project IRR, and payback years.",
            },
            "customer_priority": {
                "selected_answer": "customer_best_interest_over_nonfinanceable_overlap",
                "summary": "Customer best interest remains the reporting priority even if no financeable developer overlap appears.",
            },
        },
        "known_open_inputs": [
            "Identify whether trusted Ninhsim hourly FMP/CFMP data exists locally or requires external research.",
            "Confirm the exact proxy source to use if actual Ninhsim market series cannot be sourced.",
        ],
    }


def build_dppa_case_2_settlement_design(
    phase_a_definition: dict,
    assumptions_register: dict,
) -> dict:
    strike = phase_a_definition["strike_basis"]
    return {
        "model": "Ninhsim DPPA Case 2 Phase B Settlement Design",
        "status": "draft_ready_for_implementation",
        "contract_structure": phase_a_definition["case_identity"]["contract_structure"],
        "hourly_settlement": hourly_settlement_rules(),
        "fixed_parameters": fixed_settlement_parameters(strike),
        "market_price_source_priority": list(DEFAULT_MARKET_PRICE_SOURCE_PRIORITY),
        "market_price_source_notes": [
            "Use actual hourly CFMP or FMP series if available for Ninhsim or a credible directly transferable benchmark.",
            "If no trusted actual series is available, build a documented proxy series from repo data and mark it as provisional.",
        ],
        "separate_outputs": settlement_output_views(),
        "assumptions_trace": assumptions_register["questions"],
    }


def build_dppa_case_2_settlement_schema() -> dict:
    return settlement_schema("Ninhsim DPPA Case 2 Settlement Input Schema")


def build_dppa_case_2_edge_case_matrix() -> dict:
    return {
        "model": "Ninhsim DPPA Case 2 Phase B Edge Case Matrix",
        "status": "draft_ready_for_tests",
        "cases": [
            {
                "case_name": "matched_hour_with_positive_buyer_cfd",
                "inputs": {
                    "load_kwh": 1000.0,
                    "contracted_generation_kwh": 800.0,
                    "market_reference_price_vnd_per_kwh": 1700.0,
                    "strike_price_vnd_per_kwh": 1917.9345481618014,
                },
                "expected_behavior": "Buyer pays positive CfD top-up on matched quantity only.",
            },
            {
                "case_name": "matched_hour_with_negative_buyer_cfd_credit",
                "inputs": {
                    "load_kwh": 1000.0,
                    "contracted_generation_kwh": 800.0,
                    "market_reference_price_vnd_per_kwh": 2200.0,
                    "strike_price_vnd_per_kwh": 1917.9345481618014,
                },
                "expected_behavior": "Buyer receives a negative CfD credit because market price is above strike on matched quantity.",
            },
            {
                "case_name": "shortfall_hour_with_retail_top_up",
                "inputs": {
                    "load_kwh": 1200.0,
                    "contracted_generation_kwh": 500.0,
                    "evn_retail_rate_vnd_per_kwh": 1895.49633,
                },
                "expected_behavior": "Shortfall quantity is billed at EVN retail tariff on top of the matched DPPA block.",
            },
            {
                "case_name": "excess_generation_hour_excluded_from_buyer_settlement",
                "inputs": {
                    "load_kwh": 500.0,
                    "contracted_generation_kwh": 900.0,
                    "market_reference_price_vnd_per_kwh": 1700.0,
                },
                "expected_behavior": "Buyer settlement caps at matched quantity and excludes excess generation from CfD and EVN matched payment calculations.",
            },
        ],
    }
