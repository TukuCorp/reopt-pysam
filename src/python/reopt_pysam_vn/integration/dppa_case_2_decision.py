"""DPPA Case 2, phases E to G: market reference, developer screening, decision and close-out artifacts."""

from __future__ import annotations


def _normalize_market_series_vnd_per_kwh(
    series: list[float],
) -> tuple[list[float], str]:
    if not series:
        raise ValueError("Market reference series is empty")
    values = [float(value) for value in series]
    maximum = max(values)
    minimum = min(values)
    if maximum > 10_000.0:
        return [
            value / 1_000.0 for value in values
        ], "vnd_per_mwh_converted_to_vnd_per_kwh"
    if minimum >= 0.0:
        return values, "vnd_per_kwh_as_extracted"
    raise ValueError(
        f"Unexpected market reference value range: min={minimum}, max={maximum}"
    )


def build_dppa_case_2_market_reference_artifact(
    source_payload: dict,
    *,
    source_path: str,
    source_case: str,
) -> dict:
    selected_field = None
    market_type = None
    for candidate_field, candidate_type in (
        ("cfmp_vnd_per_mwh", "repo_actual_cfmp_transfer"),
        ("fmp_vnd_per_mwh", "repo_actual_fmp_transfer"),
        ("cfmp_vnd_per_kwh", "repo_actual_cfmp_transfer"),
        ("fmp_vnd_per_kwh", "repo_actual_fmp_transfer"),
    ):
        values = source_payload.get(candidate_field)
        if values:
            selected_field = candidate_field
            market_type = candidate_type
            normalized, normalization_method = _normalize_market_series_vnd_per_kwh(
                values
            )
            return {
                "model": "Ninhsim DPPA Case 2 Market Reference",
                "status": "repo_local_transfer",
                "market_reference_price_type": market_type,
                "selected_series_field": selected_field,
                "normalization_method": normalization_method,
                "source_case": source_case,
                "source_path": source_path,
                "hourly_series_vnd_per_kwh": normalized,
                "notes": [
                    "Market reference replaces the Phase D retail-scaled proxy with a repo-local extracted hourly series.",
                    "Series is transferred from another Vietnam project input set and should still be validated against the target site before being treated as bankable.",
                ],
            }
    raise ValueError(
        "No supported market series field found; expected cfmp/fmp series in VND/MWh or VND/kWh."
    )


def build_dppa_case_2_reopt_pysam_comparison(
    physical_summary: dict,
    settlement: dict,
    pysam_results: dict,
) -> dict:
    reopt_pv_kw = float(physical_summary["optimal_mix"]["pv_size_mw"]) * 1_000.0
    reopt_generation_kwh = float(
        physical_summary["energy_summary"]["contracted_generation_kwh"]
    )
    pysam_pv_kw = float(
        pysam_results.get("inputs", {}).get("system_capacity_kw") or 0.0
    )
    pysam_generation_kwh = float(
        pysam_results.get("inputs", {}).get("annual_generation_kwh") or 0.0
    )
    return {
        "model": "Ninhsim DPPA Case 2 REopt vs PySAM Comparison",
        "status": pysam_results.get("status", "unknown"),
        "reopt": {
            "pv_size_kw": reopt_pv_kw,
            "contracted_generation_kwh": reopt_generation_kwh,
            "buyer_blended_cost_vnd_per_kwh": float(
                settlement["summary"]["buyer_blended_cost_vnd_per_kwh"]
            ),
        },
        "pysam": {
            "system_capacity_kw": pysam_pv_kw,
            "annual_generation_kwh": pysam_generation_kwh,
            "aftertax_irr_fraction": pysam_results.get("outputs", {}).get(
                "project_return_aftertax_irr_fraction"
            ),
            "aftertax_npv_usd": pysam_results.get("outputs", {}).get(
                "project_return_aftertax_npv_usd"
            ),
            "min_dscr": pysam_results.get("outputs", {}).get("min_dscr"),
        },
        "alignment": {
            "pv_size_gap_kw": pysam_pv_kw - reopt_pv_kw,
            "annual_generation_gap_kwh": pysam_generation_kwh - reopt_generation_kwh,
        },
    }


def build_dppa_case_2_developer_screening(
    benchmark: dict,
    pysam_results: dict,
    comparison: dict,
    *,
    market_reference_artifact: dict,
    phase_e_reference: dict,
    target_irr_fraction: float | None = None,
) -> dict:
    target_irr = float(
        target_irr_fraction
        if target_irr_fraction is not None
        else pysam_results.get("inputs", {}).get("target_irr_fraction") or 0.15
    )
    irr = pysam_results.get("outputs", {}).get("project_return_aftertax_irr_fraction")
    buyer_passes = bool(benchmark["decision"]["buyer_savings_positive"])
    developer_passes = irr is not None and float(irr) >= target_irr
    combined_pass = buyer_passes and developer_passes
    if combined_pass:
        recommended_position = "advance_current_case"
    elif buyer_passes:
        recommended_position = "buyer_only_revise_finance"
    elif developer_passes:
        recommended_position = "developer_only_revise_buyer_terms"
    else:
        recommended_position = "reject_current_case"

    return {
        "model": "Ninhsim DPPA Case 2 Developer Screening",
        "status": pysam_results.get("status", "unknown"),
        "market_reference": {
            "market_reference_price_type": market_reference_artifact[
                "market_reference_price_type"
            ],
            "source_case": market_reference_artifact["source_case"],
            "source_path": market_reference_artifact["source_path"],
            "selected_series_field": market_reference_artifact["selected_series_field"],
        },
        "phase_e_reference": dict(phase_e_reference),
        "buyer_view": {
            "buyer_passes": buyer_passes,
            "buyer_minus_benchmark_vnd": float(
                benchmark["year_one_costs"]["buyer_minus_benchmark_vnd"]
            ),
            "buyer_blended_cost_vnd_per_kwh": float(
                benchmark["year_one_costs"]["buyer_blended_cost_vnd_per_kwh"]
            ),
        },
        "developer_view": {
            "target_irr_fraction": target_irr,
            "developer_passes_target_irr": developer_passes,
            "aftertax_irr_fraction": irr,
            "aftertax_npv_usd": pysam_results.get("outputs", {}).get(
                "project_return_aftertax_npv_usd"
            ),
            "min_dscr": pysam_results.get("outputs", {}).get("min_dscr"),
        },
        "comparison": comparison,
        "decision": {
            "combined_pass": combined_pass,
            "recommended_position": recommended_position,
        },
        "notes": [
            "Phase F keeps buyer and developer outputs separate, then combines them only in the final screening decision block.",
            "The screening result should be interpreted together with the market-reference source quality before any commercial recommendation is treated as final.",
        ],
    }


def build_dppa_case_2_combined_decision_artifact(
    *,
    physical_summary: dict,
    strike_sensitivity: dict,
    contract_risk: dict,
    developer_screening: dict,
) -> dict:
    market_type = developer_screening["market_reference"]["market_reference_price_type"]
    if market_type.startswith("repo_actual_"):
        market_reference_quality = "transferred_repo_local"
    elif market_type.startswith("proxy"):
        market_reference_quality = "proxy"
    else:
        market_reference_quality = "site_specific_or_external"

    recommended_position = developer_screening["decision"]["recommended_position"]
    if recommended_position.startswith("advance"):
        decision_class = "advance"
    elif recommended_position.startswith("reject"):
        decision_class = "reject"
    else:
        decision_class = "revise"

    strike_results = strike_sensitivity["strike_sweep_results"]
    lowest_buyer_premium = min(
        float(entry["buyer_minus_benchmark_vnd"]) for entry in strike_results
    )
    best_developer_npv = max(
        (
            float(entry["developer_npv_usd"])
            for entry in strike_results
            if entry["developer_npv_usd"] is not None
        ),
        default=None,
    )
    excess_stress = contract_risk["excess_treatment_sensitivity"]["results"][-1]

    return {
        "model": "Ninhsim DPPA Case 2 Combined Decision",
        "status": developer_screening.get("status", "unknown"),
        "case_identity": dict(physical_summary.get("case_identity", {})),
        "site_and_market_basis": {
            **dict(physical_summary.get("site_load_basis", {})),
            **dict(developer_screening.get("market_reference", {})),
        },
        "physical_summary": {
            "optimal_mix": dict(physical_summary.get("optimal_mix", {})),
            "energy_summary": dict(physical_summary.get("energy_summary", {})),
            "reopt_financial": dict(physical_summary.get("financial", {})),
        },
        "buyer_summary": dict(developer_screening.get("buyer_view", {})),
        "developer_summary": dict(developer_screening.get("developer_view", {})),
        "contract_risk_summary": {
            "adder_results": list(contract_risk["adder_sensitivity"]["results"]),
            "kpp_results": list(contract_risk["kpp_sensitivity"]["results"]),
            "excess_treatment_results": list(
                contract_risk["excess_treatment_sensitivity"]["results"]
            ),
        },
        "strike_summary": {
            "negotiation_summary": dict(strike_sensitivity["negotiation_summary"]),
            "strike_sweep_results": list(strike_results),
        },
        "critical_findings": {
            "buyer_premium_vnd": float(
                developer_screening["buyer_view"]["buyer_minus_benchmark_vnd"]
            ),
            "lowest_tested_buyer_premium_vnd": lowest_buyer_premium,
            "best_tested_developer_npv_usd": best_developer_npv,
            "excess_cfd_stress_vnd": float(
                excess_stress["buyer_excess_cfd_payment_vnd"]
            ),
            "negative_or_null_irr": developer_screening["developer_view"][
                "aftertax_irr_fraction"
            ]
            is None,
        },
        "decision": {
            "combined_pass": bool(developer_screening["decision"]["combined_pass"]),
            "recommended_position": recommended_position,
            "decision_class": decision_class,
            "market_reference_quality": market_reference_quality,
        },
        "notes": [
            "Phase G combines the published Phase C-F artifacts without rerunning the underlying physical, settlement, or PySAM engines.",
            "The current combined recommendation should be read as a case-screening closeout, not as a substitute for new commercial assumptions or a site-specific CFMP/FMP dataset.",
        ],
    }


def build_dppa_case_2_final_summary_artifact(
    *,
    combined_decision: dict,
    phase_artifact_paths: dict[str, str],
) -> dict:
    history = [
        {
            "phase": "Phase C",
            "focus": "physical sizing and energy-balance summary",
            "artifact_path": phase_artifact_paths["phase_c"],
        },
        {
            "phase": "Phase D",
            "focus": "buyer settlement and benchmark baseline",
            "artifact_path": phase_artifact_paths["phase_d"],
        },
        {
            "phase": "Phase E",
            "focus": "strike and contract-risk sensitivities",
            "artifact_path": phase_artifact_paths["phase_e"],
        },
        {
            "phase": "Phase F",
            "focus": "market replacement and developer validation",
            "artifact_path": phase_artifact_paths["phase_f"],
        },
        {
            "phase": "Phase G",
            "focus": "combined decision package",
            "artifact_path": phase_artifact_paths["phase_g"],
        },
    ]
    return {
        "model": "Ninhsim DPPA Case 2 Final Summary",
        "status": combined_decision.get("status", "unknown"),
        "case_identity": dict(combined_decision.get("case_identity", {})),
        "final_decision": dict(combined_decision.get("decision", {})),
        "critical_findings": dict(combined_decision.get("critical_findings", {})),
        "case_history": history,
        "closeout": {
            "separate_final_report_warranted": True,
            "reason": "The combined-decision artifact benefits from a separate closeout report because the Case 2 workflow spans multiple phases and ends with an explicit reject-or-revise recommendation.",
        },
        "notes": [
            "The final summary exists to close out the full Case 2 phase sequence in one artifact and point reviewers to the canonical phase outputs.",
        ],
    }
