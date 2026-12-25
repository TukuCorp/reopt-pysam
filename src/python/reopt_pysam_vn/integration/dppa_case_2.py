"""Helpers for Ninhsim DPPA Case 2 definition, physical summary, and settlement."""

from __future__ import annotations

from dataclasses import replace

from reopt_pysam_vn.common.assumptions import exchange_rate as _resolve_exchange_rate
from reopt_pysam_vn.common.series import (
    annual_energy_kwh,
    financial_value,
    pad_to_8760,
    pad_to_length,
    sum_series,
    sum_series_to_length,
)
from reopt_pysam_vn.integration.dppa_case_2_decision import (  # noqa: F401  re-exported
    build_dppa_case_2_combined_decision_artifact,
    build_dppa_case_2_developer_screening,
    build_dppa_case_2_final_summary_artifact,
    build_dppa_case_2_market_reference_artifact,
    build_dppa_case_2_reopt_pysam_comparison,
)
from reopt_pysam_vn.integration.dppa_case_2_definition import (  # noqa: F401  re-exported
    _strike_usd_per_kwh,
    build_dppa_case_2_assumptions_register,
    build_dppa_case_2_edge_case_matrix,
    build_dppa_case_2_phase_a_definition,
    build_dppa_case_2_settlement_design,
    build_dppa_case_2_settlement_schema,
)
from reopt_pysam_vn.integration.dppa_settlement_design import (
    DEFAULT_CONTRACT_STRUCTURE,
    DEFAULT_DPPA_ADDER_VND_PER_KWH,
    DEFAULT_EXCESS_GENERATION_TREATMENT,
    DEFAULT_KPP_FACTOR,
    DEFAULT_MARKET_PRICE_SOURCE_PRIORITY,
    DEFAULT_SETTLEMENT_QUANTITY_RULE,
    DEFAULT_STRIKE_DISCOUNT_FRACTION,
    DEFAULT_STRIKE_ESCALATION_FRACTION,
)
from reopt_pysam_vn.integration.settlement import (
    compute_hourly_settlement_typed as _compute_typed_settlement,
)
from reopt_pysam_vn.integration.settlement import (
    legacy_case2_dict_from_result as _legacy_dict_from_result,
)
from reopt_pysam_vn.integration.settlement import (
    resolve_strike_weighted_discount as _resolve_strike_weighted_discount,
)
from reopt_pysam_vn.integration.settlement import (
    settlement_inputs_from_legacy_case2_dict as _typed_inputs_from_legacy_dict,
)
from reopt_pysam_vn.reopt.preprocess import apply_vietnam_defaults, load_vietnam_data

_pad_to_8760 = pad_to_8760

_sum_series = sum_series

_annual_energy_kwh = annual_energy_kwh

_financial_value = financial_value


def _load_series(values: list[float]) -> list[float]:
    return [float(value) for value in values]


def _load_retail_series(extracted: dict) -> list[float]:
    return _load_series(extracted["evn_tariff"]["tou_energy_rates_vnd_per_kwh"])


def _buyer_passes_benchmark(benchmark: dict) -> bool:
    return bool(benchmark["decision"]["buyer_savings_positive"])


def _developer_passes_target(result: dict | None, target_irr_fraction: float) -> bool:
    if result is None:
        return False
    irr = result.get("outputs", {}).get("project_return_aftertax_irr_fraction")
    return irr is not None and float(irr) >= float(target_irr_fraction)


def _copy_settlement_inputs_with_overrides(
    settlement_inputs: dict,
    *,
    strike_price_vnd_per_kwh: float | None = None,
    dppa_adder_vnd_per_kwh: float | None = None,
    kpp_factor: float | None = None,
    excess_generation_treatment: str | None = None,
) -> dict:
    updated = dict(settlement_inputs)
    if strike_price_vnd_per_kwh is not None:
        updated["strike_price_vnd_per_kwh"] = float(strike_price_vnd_per_kwh)
    if dppa_adder_vnd_per_kwh is not None:
        updated["dppa_adder_vnd_per_kwh"] = float(dppa_adder_vnd_per_kwh)
    if kpp_factor is not None:
        updated["kpp_factor"] = float(kpp_factor)
    if excess_generation_treatment is not None:
        updated["excess_generation_treatment"] = excess_generation_treatment
    return updated


def _build_developer_case_result(
    developer_base_inputs,
    *,
    strike_price_vnd_per_kwh: float,
    exchange_rate_vnd_per_usd: float,
    developer_runner,
):
    if developer_base_inputs is None:
        return None
    target_irr = float(developer_base_inputs.target_irr_fraction)
    candidate_inputs = replace(
        developer_base_inputs,
        ppa_price_input_usd_per_kwh=float(strike_price_vnd_per_kwh)
        / float(exchange_rate_vnd_per_usd),
        metadata={
            **dict(developer_base_inputs.metadata),
            "year_one_ppa_price_vnd_per_kwh": float(strike_price_vnd_per_kwh),
            "year_one_ppa_price_usd_per_kwh": float(strike_price_vnd_per_kwh)
            / float(exchange_rate_vnd_per_usd),
        },
    )
    result = developer_runner(candidate_inputs)
    return {
        "result": result,
        "target_irr_fraction": target_irr,
        "passes_target": _developer_passes_target(result, target_irr),
    }


_pad_to_length = pad_to_length

_sum_series_to_length = sum_series_to_length

def _load_reopt_delivery_profile(results: dict) -> list[float]:
    pv = results.get("PV", {})
    wind = results.get("Wind", {})
    storage = results.get("ElectricStorage", {})
    return _sum_series(
        pv.get("electric_to_load_series_kw", []),
        wind.get("electric_to_load_series_kw", []),
        storage.get("storage_to_load_series_kw", []),
    )


def _load_reopt_export_profile(results: dict) -> list[float]:
    pv = results.get("PV", {})
    wind = results.get("Wind", {})
    return _sum_series(
        pv.get("electric_to_grid_series_kw", []),
        wind.get("electric_to_grid_series_kw", []),
    )


def _load_reopt_charge_profile(results: dict) -> list[float]:
    pv = results.get("PV", {})
    wind = results.get("Wind", {})
    return _sum_series(
        pv.get("electric_to_storage_series_kw", []),
        wind.get("electric_to_storage_series_kw", []),
    )


def _load_reopt_curtailment_profile(results: dict) -> list[float]:
    pv = results.get("PV", {})
    wind = results.get("Wind", {})
    return _sum_series(
        pv.get("electric_curtailed_series_kw", []),
        wind.get("electric_curtailed_series_kw", []),
    )


def _load_reopt_grid_supply_profile(results: dict) -> list[float]:
    utility = results.get("ElectricUtility", {})
    return _pad_to_8760(utility.get("electric_to_load_series_kw", []))


def build_scenario_dppa_case_2(extracted: dict) -> dict:
    scenario = {
        "Site": {
            "latitude": extracted["site"]["latitude"],
            "longitude": extracted["site"]["longitude"],
        },
        "ElectricLoad": {
            "loads_kw": _load_series(extracted["loads_kw"]),
            "year": extracted.get("data_year", 2024),
        },
        "PV": {
            "min_kw": 0.0,
            "max_kw": 80_000.0,
            "installed_cost_per_kw": 750.0,
            "om_cost_per_kw": 6.0,
            "location": "ground",
            "tilt": extracted["site"]["latitude"],
            "azimuth": 180.0,
            "dc_ac_ratio": 1.2,
            "losses": 0.14,
            "can_wholesale": True,
            "can_net_meter": False,
            "can_export_beyond_nem_limit": True,
            "can_curtail": True,
        },
        "Wind": {
            "min_kw": 0.0,
            "max_kw": 0.0,
            "production_factor_series": [],
        },
        "ElectricStorage": {
            "min_kw": 0.0,
            "max_kw": 30_000.0,
            "min_kwh": 0.0,
            "max_kwh": 120_000.0,
            "installed_cost_per_kw": 200.0,
            "installed_cost_per_kwh": 200.0,
            "installed_cost_constant": 0.0,
            "replace_cost_per_kw": 100.0,
            "replace_cost_per_kwh": 100.0,
            "battery_replacement_year": 10,
            "inverter_replacement_year": 10,
            "soc_min_fraction": 0.15,
            "charge_efficiency": 0.95,
            "discharge_efficiency": 0.95,
            "om_cost_fraction_of_installed_cost": 0.01,
            "can_grid_charge": False,
        },
        "Financial": {
            "analysis_years": 20,
            "owner_tax_rate_fraction": 0.0575,
            "offtaker_tax_rate_fraction": 0.20,
            "owner_discount_rate_fraction": 0.08,
            "offtaker_discount_rate_fraction": 0.10,
            "elec_cost_escalation_rate_fraction": DEFAULT_STRIKE_ESCALATION_FRACTION,
            "om_cost_escalation_rate_fraction": 0.04,
        },
        "_meta": {
            "scenario": "DPPA_CASE_2",
            "name": "Ninhsim DPPA Case 2 - synthetic DPPA buyer-cost workflow",
            "site": dict(extracted["site"]),
            "description": (
                "Synthetic / financial DPPA physical sizing case for Ninhsim. "
                "REopt handles PV plus optional storage sizing and hourly energy flows, while buyer settlement is computed in post-processing under a matched-volume CfD ledger."
            ),
            "contract_type": DEFAULT_CONTRACT_STRUCTURE,
            "buyer_settlement_model": "post_processed_hourly_cfd",
            "settlement_quantity_rule": DEFAULT_SETTLEMENT_QUANTITY_RULE,
            "excess_generation_treatment": DEFAULT_EXCESS_GENERATION_TREATMENT,
            "battery_grid_charging_allowed": False,
            "storage_requirement": "optional_reopt_choice",
            "strike_discount_fraction": DEFAULT_STRIKE_DISCOUNT_FRACTION,
            "strike_anchor": "95_percent_of_weighted_evn_tariff",
            "strike_escalation": "matches_evn_escalation",
            "market_price_source_priority": list(DEFAULT_MARKET_PRICE_SOURCE_PRIORITY),
            "reopt_objective": "minimum_lifecycle_cost_with_post_processed_buyer_settlement_screen",
            "customer_priority": "customer_best_interest_first",
        },
    }
    vietnam_data = load_vietnam_data()
    apply_vietnam_defaults(
        scenario,
        vietnam_data,
        customer_type=extracted["site"]["customer_type"],
        voltage_level=extracted["site"]["voltage_level"],
        region=extracted["site"]["region"],
        pv_type="ground",
        wind_type="onshore",
        apply_financials=False,
        apply_tariff=True,
        apply_emissions=True,
        apply_tech_costs=False,
        apply_export_rules=True,
        apply_zero_incentives=True,
    )
    scenario["ElectricTariff"].pop("tou_energy_rates_vnd_per_kwh", None)
    return scenario


def build_dppa_case_2_market_proxy(extracted: dict) -> dict:
    # Delegates the proxy fraction to the shared market-reference module (PHASE-04)
    # while preserving the exact dict shape and note strings this function has
    # always emitted. The shared helper reproduces the same `wholesale / weighted`
    # division, so the series is value-preserving by construction (CON-004).
    from reopt_pysam_vn.integration.market_reference import market_proxy_fraction

    retail_series = _load_retail_series(extracted)
    fraction = market_proxy_fraction(extracted)
    hourly = [rate * fraction for rate in retail_series]
    return {
        "model": "Ninhsim DPPA Case 2 Market Proxy",
        "status": "proxy",
        "market_reference_price_type": "proxy_cfmp_or_fmp",
        "proxy_method": "hourly_evn_tariff_scaled_by_weighted_wholesale_ratio",
        "proxy_fraction_of_evn": fraction,
        "hourly_series_vnd_per_kwh": hourly,
        "notes": [
            "Proxy uses the repo wholesale benchmark divided by the weighted EVN tariff and scales the hourly EVN retail series by that ratio.",
            "Replace with actual hourly CFMP/FMP once a trusted market series is available.",
        ],
    }


def build_dppa_case_2_settlement_inputs(
    results: dict,
    extracted: dict,
    scenario: dict,
    *,
    actual_market_series_vnd_per_kwh: list[float] | None = None,
    market_reference_price_type: str | None = None,
    market_reference_artifact: dict | None = None,
) -> dict:
    load_series = _load_series(extracted["loads_kw"])
    horizon = len(load_series)
    contracted_generation = _sum_series_to_length(
        horizon,
        results.get("PV", {}).get("electric_to_load_series_kw", []),
        results.get("PV", {}).get("electric_to_grid_series_kw", []),
        results.get("Wind", {}).get("electric_to_load_series_kw", []),
        results.get("Wind", {}).get("electric_to_grid_series_kw", []),
    )
    if market_reference_artifact is not None:
        market_series = _pad_to_length(
            market_reference_artifact["hourly_series_vnd_per_kwh"], horizon
        )
        market_type = market_reference_artifact["market_reference_price_type"]
        notes = list(market_reference_artifact.get("notes", []))
    elif actual_market_series_vnd_per_kwh is None:
        proxy = build_dppa_case_2_market_proxy(extracted)
        market_series = _pad_to_length(proxy["hourly_series_vnd_per_kwh"], horizon)
        market_type = proxy["market_reference_price_type"]
        notes = list(proxy["notes"])
    else:
        market_series = _pad_to_length(actual_market_series_vnd_per_kwh, horizon)
        market_type = market_reference_price_type or "cfmp"
        notes = [
            "Settlement uses an externally supplied hourly market reference series."
        ]
    return {
        "settlement_quantity_rule": DEFAULT_SETTLEMENT_QUANTITY_RULE,
        "matched_quantity_rule": DEFAULT_SETTLEMENT_QUANTITY_RULE,
        "excess_generation_treatment": DEFAULT_EXCESS_GENERATION_TREATMENT,
        "market_reference_price_type": market_type,
        "load_kwh_series": load_series,
        "contracted_generation_kwh_series": contracted_generation,
        "market_reference_price_vnd_per_kwh_series": market_series,
        "evn_retail_rate_vnd_per_kwh_series": _pad_to_length(
            _load_retail_series(extracted), horizon
        ),
        "strike_price_vnd_per_kwh": _resolve_strike_weighted_discount(
            float(extracted["benchmark"]["weighted_evn_price_vnd_per_kwh"])
        ),
        "dppa_adder_vnd_per_kwh": DEFAULT_DPPA_ADDER_VND_PER_KWH,
        "kpp_factor": DEFAULT_KPP_FACTOR,
        # Was a hardcoded 25,000 fallback; unified onto the canonical 26,400
        # (ASM-002) in plans/2026-07-26-post-backlog-architecture-plan.md PHASE-05 Commit 2.
        "exchange_rate_vnd_per_usd": _resolve_exchange_rate(
            load_vietnam_data(),
            extracted={"benchmark": extracted["benchmark"]},
        ),
        "notes": notes,
        "scenario_metadata": scenario.get("_meta", {}),
        "market_reference_source": (
            None
            if market_reference_artifact is None
            else dict(market_reference_artifact)
        ),
    }


def build_dppa_case_2_physical_summary(
    results: dict,
    extracted: dict,
    scenario: dict,
) -> dict:
    delivery = _load_reopt_delivery_profile(results)
    exports = _load_reopt_export_profile(results)
    charge = _load_reopt_charge_profile(results)
    curtailed = _load_reopt_curtailment_profile(results)
    grid = _load_reopt_grid_supply_profile(results)
    renewable_generation = _sum_series(
        results.get("PV", {}).get("electric_to_load_series_kw", []),
        results.get("PV", {}).get("electric_to_grid_series_kw", []),
        results.get("Wind", {}).get("electric_to_load_series_kw", []),
        results.get("Wind", {}).get("electric_to_grid_series_kw", []),
    )
    total_load_kwh = sum(
        max(0.0, value) for value in _load_series(extracted["loads_kw"])
    )
    delivered_kwh = sum(max(0.0, value) for value in delivery)
    export_kwh = sum(max(0.0, value) for value in exports)
    contracted_generation_kwh = sum(max(0.0, value) for value in renewable_generation)
    charge_kwh = sum(max(0.0, value) for value in charge)
    curtailed_kwh = sum(max(0.0, value) for value in curtailed)
    grid_kwh = sum(max(0.0, value) for value in grid)
    pv_size_kw = float(results.get("PV", {}).get("size_kw") or 0.0)
    wind_size_kw = float(results.get("Wind", {}).get("size_kw") or 0.0)
    battery_power_kw = float(results.get("ElectricStorage", {}).get("size_kw") or 0.0)
    battery_capacity_kwh = float(
        results.get("ElectricStorage", {}).get("size_kwh") or 0.0
    )
    duration_hours = (
        battery_capacity_kwh / battery_power_kw if battery_power_kw else 0.0
    )
    matched_fraction = delivered_kwh / total_load_kwh if total_load_kwh else 0.0
    contracted_fraction = (
        contracted_generation_kwh / total_load_kwh if total_load_kwh else 0.0
    )

    return {
        "model": "Ninhsim DPPA Case 2 Physical Summary",
        "status": results.get("status", "unknown"),
        "case_identity": {
            "scenario_family": "DPPA Case 2",
            "contract_structure": DEFAULT_CONTRACT_STRUCTURE,
            "settlement_quantity_rule": DEFAULT_SETTLEMENT_QUANTITY_RULE,
            "excess_generation_treatment": DEFAULT_EXCESS_GENERATION_TREATMENT,
        },
        "site_load_basis": {
            "annual_load_gwh": float(extracted["benchmark"]["annual_load_gwh"]),
            "customer_type": extracted["site"]["customer_type"],
            "voltage_level": extracted["site"]["voltage_level"],
            "region": extracted["site"]["region"],
        },
        "optimal_mix": {
            "pv_size_mw": pv_size_kw / 1_000.0,
            "wind_size_mw": wind_size_kw / 1_000.0,
            "bess_mw": battery_power_kw / 1_000.0,
            "bess_mwh": battery_capacity_kwh / 1_000.0,
            "bess_duration_hours": duration_hours,
        },
        "energy_summary": {
            "pv_gwh": _annual_energy_kwh(results.get("PV", {})) / 1_000_000.0,
            "wind_gwh": _annual_energy_kwh(results.get("Wind", {})) / 1_000_000.0,
            "matched_delivery_kwh": delivered_kwh,
            "contracted_generation_kwh": contracted_generation_kwh,
            "grid_supplied_kwh": grid_kwh,
            "exported_generation_kwh": export_kwh,
            "curtailed_generation_kwh": curtailed_kwh,
            "renewable_charged_to_battery_kwh": charge_kwh,
            "total_load_kwh": total_load_kwh,
            "matched_fraction_of_load": matched_fraction,
            "contracted_fraction_of_load": contracted_fraction,
        },
        "design_checks": {
            "wind_disabled": wind_size_kw <= 1e-9,
            "storage_is_optional": scenario.get("_meta", {}).get("storage_requirement")
            == "optional_reopt_choice",
            "battery_grid_charging_requested": bool(
                scenario.get("ElectricStorage", {}).get("can_grid_charge", False)
            ),
        },
        "financial": {
            "reopt_npv_usd": float(results.get("Financial", {}).get("npv") or 0.0),
            "analysis_years": int(
                results.get("Financial", {}).get("analysis_years") or 20
            ),
            "owner_discount_rate_fraction": _financial_value(
                results, "owner_discount_rate_fraction", 0.08
            ),
            "offtaker_discount_rate_fraction": _financial_value(
                results, "offtaker_discount_rate_fraction", 0.10
            ),
            "elec_cost_escalation_rate_fraction": _financial_value(
                results,
                "elec_cost_escalation_rate_fraction",
                DEFAULT_STRIKE_ESCALATION_FRACTION,
            ),
        },
        "notes": [
            "Physical summary keeps REopt sizing and hourly energy flows separate from buyer-side synthetic DPPA settlement.",
            "Contracted generation is limited to renewable generator output before the matched-load cap is applied in settlement; storage discharge is tracked separately inside physical delivery.",
        ],
    }


def run_dppa_case_2_buyer_settlement(settlement_inputs: dict) -> dict:
    """Legacy dict entry point over the typed settlement core.

    Translates the Case-2 ``settlement_inputs`` dict onto ``SettlementInputs``,
    runs the typed engine, and translates the result back onto the historical
    dict shape (``hour_index`` ledger, ``summary`` block, USD conversions).
    Short input series are padded to 8760; padded zero hours contribute
    nothing to the totals.
    """
    typed_inputs = _typed_inputs_from_legacy_dict(settlement_inputs)
    typed_result = _compute_typed_settlement(typed_inputs)
    return _legacy_dict_from_result(
        typed_result,
        typed_inputs,
        market_reference_price_type=settlement_inputs["market_reference_price_type"],
        settlement_quantity_rule=settlement_inputs["settlement_quantity_rule"],
        excess_generation_treatment=settlement_inputs["excess_generation_treatment"],
    )


def build_dppa_case_2_buyer_benchmark(
    physical_summary: dict,
    settlement: dict,
) -> dict:
    hourly_ledger = settlement["hourly_ledger"]
    benchmark_total = sum(
        float(entry["load_kwh"]) * float(entry["evn_retail_rate_vnd_per_kwh"])
        for entry in hourly_ledger
    )
    buyer_total = float(settlement["summary"]["buyer_total_payment_vnd"])
    total_load = float(settlement["summary"]["total_consumed_load_kwh"])
    benchmark_blended = benchmark_total / total_load if total_load else 0.0
    buyer_savings = max(0.0, benchmark_total - buyer_total)
    buyer_premium = max(0.0, buyer_total - benchmark_total)
    delta = buyer_total - benchmark_total

    return {
        "model": "Ninhsim DPPA Case 2 Buyer Benchmark",
        "status": settlement.get("status", "unknown"),
        "case_identity": physical_summary.get("case_identity", {}),
        "site_load_basis": physical_summary.get("site_load_basis", {}),
        "year_one_costs": {
            "buyer_total_payment_vnd": buyer_total,
            "benchmark_evn_total_cost_vnd": benchmark_total,
            "buyer_savings_vs_evn_vnd": buyer_savings,
            "buyer_premium_vs_evn_vnd": buyer_premium,
            "buyer_minus_benchmark_vnd": delta,
            "buyer_blended_cost_vnd_per_kwh": float(
                settlement["summary"]["buyer_blended_cost_vnd_per_kwh"]
            ),
            "benchmark_blended_cost_vnd_per_kwh": benchmark_blended,
        },
        "risk_summary": {
            "matched_quantity_kwh": float(
                settlement["summary"]["matched_quantity_kwh"]
            ),
            "shortfall_quantity_kwh": float(
                settlement["summary"]["shortfall_quantity_kwh"]
            ),
            "excess_quantity_kwh": float(settlement["summary"]["excess_quantity_kwh"]),
            "hours_with_negative_cfd_credit": int(
                settlement["summary"]["hours_with_negative_cfd_credit"]
            ),
        },
        "decision": {
            "buyer_savings_positive": buyer_savings > 0.0,
            "customer_premium_present": buyer_premium > 0.0,
            "recommended_position": (
                "buyer_savings_vs_evn"
                if buyer_savings > 0.0
                else "customer_premium_vs_evn"
            ),
        },
    }


def build_dppa_case_2_strike_sensitivity(
    settlement_inputs: dict,
    physical_summary: dict,
    *,
    strike_discount_fractions: tuple[float, ...] = (0.15, 0.10, 0.05, 0.0),
    developer_base_inputs=None,
    developer_runner=None,
) -> dict:
    benchmark_price = float(
        physical_summary["financial"].get("weighted_evn_price_vnd_per_kwh")
        or physical_summary.get("site_load_basis", {}).get(
            "weighted_evn_price_vnd_per_kwh", 0.0
        )
        or settlement_inputs["strike_price_vnd_per_kwh"]
        / (1.0 - DEFAULT_STRIKE_DISCOUNT_FRACTION)
    )
    # Was a hardcoded 25,000 fallback; unified onto the canonical 26,400
    # (ASM-002) in plans/2026-07-26-post-backlog-architecture-plan.md PHASE-05 Commit 2.
    exchange_rate = _resolve_exchange_rate(
        load_vietnam_data(),
        caller_value=settlement_inputs.get("exchange_rate_vnd_per_usd"),
    )
    active_runner = developer_runner
    if developer_base_inputs is not None and active_runner is None:
        from reopt_pysam_vn.pysam.single_owner import run_single_owner_model

        active_runner = run_single_owner_model

    strike_results = []
    overlap = []
    buyer_only = []
    developer_only = []

    for discount in strike_discount_fractions:
        strike_price = benchmark_price * (1.0 - float(discount))
        candidate_inputs = _copy_settlement_inputs_with_overrides(
            settlement_inputs,
            strike_price_vnd_per_kwh=strike_price,
        )
        settlement = run_dppa_case_2_buyer_settlement(candidate_inputs)
        benchmark = build_dppa_case_2_buyer_benchmark(physical_summary, settlement)
        developer_case = _build_developer_case_result(
            developer_base_inputs,
            strike_price_vnd_per_kwh=strike_price,
            exchange_rate_vnd_per_usd=exchange_rate,
            developer_runner=active_runner,
        )
        developer_result = developer_case["result"] if developer_case else None
        developer_pass = developer_case["passes_target"] if developer_case else False
        buyer_pass = _buyer_passes_benchmark(benchmark)
        entry = {
            "strike_discount_fraction": float(discount),
            "strike_price_vnd_per_kwh": float(strike_price),
            "buyer_blended_cost_vnd_per_kwh": float(
                benchmark["year_one_costs"]["buyer_blended_cost_vnd_per_kwh"]
            ),
            "buyer_minus_benchmark_vnd": float(
                benchmark["year_one_costs"]["buyer_minus_benchmark_vnd"]
            ),
            "buyer_passes": buyer_pass,
            "developer_passes": developer_pass,
            "developer_irr_fraction": (
                None
                if developer_result is None
                else developer_result.get("outputs", {}).get(
                    "project_return_aftertax_irr_fraction"
                )
            ),
            "developer_npv_usd": (
                None
                if developer_result is None
                else developer_result.get("outputs", {}).get(
                    "project_return_aftertax_npv_usd"
                )
            ),
        }
        strike_results.append(entry)
        if buyer_pass and developer_pass:
            overlap.append(entry)
        elif buyer_pass:
            buyer_only.append(entry)
        elif developer_pass:
            developer_only.append(entry)

    if overlap:
        recommended_position = "buyer_and_developer_overlap"
    elif buyer_only:
        recommended_position = "buyer_only_no_overlap"
    elif developer_only:
        recommended_position = "developer_only_no_overlap"
    else:
        recommended_position = "no_viable_case_found"

    return {
        "model": "Ninhsim DPPA Case 2 Strike Sensitivity",
        "status": "ok",
        "case_identity": physical_summary.get("case_identity", {}),
        "buyer_screen": {
            "benchmark_anchor_vnd_per_kwh": benchmark_price,
            "strike_discount_fractions": [
                float(value) for value in strike_discount_fractions
            ],
        },
        "developer_screen": {
            "included": developer_base_inputs is not None,
            "target_irr_fraction": (
                None
                if developer_base_inputs is None
                else float(developer_base_inputs.target_irr_fraction)
            ),
        },
        "strike_sweep_results": strike_results,
        "negotiation_summary": {
            "overlap_found": bool(overlap),
            "overlap_candidates": overlap,
            "buyer_only_candidates": buyer_only,
            "developer_only_candidates": developer_only,
            "recommended_position": recommended_position,
        },
        "notes": [
            "Strike sensitivity reuses the frozen Phase D buyer ledger and varies only the year-one strike anchor for the negotiation screen.",
            "Developer overlap is optional and uses the existing PySAM Single Owner runtime when finance inputs are supplied.",
        ],
    }


def build_dppa_case_2_contract_risk_sensitivity(
    settlement_inputs: dict,
    physical_summary: dict,
    *,
    dppa_adder_multipliers: tuple[float, ...] = (0.75, 1.0, 1.25),
    kpp_multipliers: tuple[float, ...] = (0.98, 1.0, 1.02),
    excess_generation_treatments: tuple[str, ...] = (
        "excluded_from_buyer_settlement",
        "cfd_on_excess_generation",
    ),
) -> dict:
    base_adder = float(settlement_inputs["dppa_adder_vnd_per_kwh"])
    base_kpp = float(settlement_inputs["kpp_factor"])
    base_strike = float(settlement_inputs["strike_price_vnd_per_kwh"])
    market_series = _load_series(
        settlement_inputs["market_reference_price_vnd_per_kwh_series"]
    )
    generation_series = _load_series(
        settlement_inputs["contracted_generation_kwh_series"]
    )
    load_series = _load_series(settlement_inputs["load_kwh_series"])

    adder_results = []
    for multiplier in dppa_adder_multipliers:
        candidate_inputs = _copy_settlement_inputs_with_overrides(
            settlement_inputs,
            dppa_adder_vnd_per_kwh=base_adder * float(multiplier),
        )
        settlement = run_dppa_case_2_buyer_settlement(candidate_inputs)
        benchmark = build_dppa_case_2_buyer_benchmark(physical_summary, settlement)
        adder_results.append(
            {
                "adder_multiplier": float(multiplier),
                "dppa_adder_vnd_per_kwh": float(
                    candidate_inputs["dppa_adder_vnd_per_kwh"]
                ),
                "buyer_minus_benchmark_vnd": float(
                    benchmark["year_one_costs"]["buyer_minus_benchmark_vnd"]
                ),
                "buyer_blended_cost_vnd_per_kwh": float(
                    benchmark["year_one_costs"]["buyer_blended_cost_vnd_per_kwh"]
                ),
            }
        )

    kpp_results = []
    for multiplier in kpp_multipliers:
        candidate_inputs = _copy_settlement_inputs_with_overrides(
            settlement_inputs,
            kpp_factor=base_kpp * float(multiplier),
        )
        settlement = run_dppa_case_2_buyer_settlement(candidate_inputs)
        benchmark = build_dppa_case_2_buyer_benchmark(physical_summary, settlement)
        kpp_results.append(
            {
                "kpp_multiplier": float(multiplier),
                "kpp_factor": float(candidate_inputs["kpp_factor"]),
                "buyer_minus_benchmark_vnd": float(
                    benchmark["year_one_costs"]["buyer_minus_benchmark_vnd"]
                ),
                "buyer_blended_cost_vnd_per_kwh": float(
                    benchmark["year_one_costs"]["buyer_blended_cost_vnd_per_kwh"]
                ),
            }
        )

    excess_results = []
    base_settlement = run_dppa_case_2_buyer_settlement(settlement_inputs)
    base_benchmark = build_dppa_case_2_buyer_benchmark(
        physical_summary, base_settlement
    )
    for treatment in excess_generation_treatments:
        extra_cfd_payment = 0.0
        if treatment == "cfd_on_excess_generation":
            extra_cfd_payment = sum(
                max(0.0, generation - min(load, generation)) * (base_strike - market)
                for load, generation, market in zip(
                    load_series, generation_series, market_series
                )
            )
        buyer_minus_benchmark = float(
            base_benchmark["year_one_costs"]["buyer_minus_benchmark_vnd"]
            + extra_cfd_payment
        )
        excess_results.append(
            {
                "excess_generation_treatment": treatment,
                "buyer_excess_cfd_payment_vnd": extra_cfd_payment,
                "buyer_minus_benchmark_vnd": buyer_minus_benchmark,
                "buyer_blended_cost_vnd_per_kwh": (
                    float(base_settlement["summary"]["buyer_blended_cost_vnd_per_kwh"])
                    + extra_cfd_payment
                    / float(base_settlement["summary"]["total_consumed_load_kwh"])
                ),
            }
        )

    return {
        "model": "Ninhsim DPPA Case 2 Contract Risk Sensitivity",
        "status": "ok",
        "case_identity": physical_summary.get("case_identity", {}),
        "adder_sensitivity": {
            "base_dppa_adder_vnd_per_kwh": base_adder,
            "results": adder_results,
        },
        "kpp_sensitivity": {
            "base_kpp_factor": base_kpp,
            "results": kpp_results,
        },
        "excess_treatment_sensitivity": {
            "base_excess_generation_treatment": settlement_inputs[
                "excess_generation_treatment"
            ],
            "results": excess_results,
        },
        "notes": [
            "Contract-risk sensitivity keeps the solved physical output fixed and varies settlement-rule parameters only.",
            "The excess-generation variant adds CfD exposure on excess renewable generation as a stress case against the customer-first base rule.",
        ],
    }
