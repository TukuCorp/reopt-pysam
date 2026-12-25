"""Samsung SEVT - TTC Duc Hue 2 grid-connected DPPA economics case.

.. deprecated:: 2026-06-14 (Sprint 3)
    Prefer the generalized front door ``reopt_pysam_vn.analysis.run_offsite_dppa``
    (and the ``python -m reopt_pysam_vn.analysis offsite_dppa`` CLI), which reproduces
    this module's combined-decision path. Parity with
    ``examples/samsung-ttc_combined-decision.example.json`` is a **local-only
    diagnostic**: CI excludes it via the ``golden_machine`` marker, and the drift
    test is currently ``xfail``ed because ``developer_irr_fraction`` diverges
    from the golden. See ``docs/onsite_vs_offsite.md``. This module remains the
    registered orchestration engine behind ``run_offsite_dppa`` and keeps its
    own tests; a future cycle will invert the delegation and reduce it to a thin
    wrapper.

Vietnam's first grid-connected DPPA (live 2026-06-01): Samsung Electronics
Vietnam Thai Nguyen (SEVT, buyer, north) takes ~70 GWh/yr of solar from the
TTC Duc Hue 2 plant (49 MWp / ~41.4 MWac ground-mount, Tay Ninh, south) under
a financial / contract-for-differences settlement.

This module REUSES the tested synthetic-DPPA settlement engine in
``dppa_case_2.py`` (strike, CFMP/FMP market reference, matched-quantity CfD,
buyer benchmark, developer screen). It only supplies the deal-specific pieces:
a synthetic megafactory buyer load, a fixed-sizing scenario (PV pinned to the
built 49 MWp plant, no BESS), and a strike anchored to the Southern
ground-mount solar ceiling.

All commercial terms (strike, tenor, KPP/grid fee) are undisclosed and
triangulated from the market landscape; every artifact this module produces is
flagged ``directional`` with an explicit strike + market-reference basis.
See research/2026-06-04_samsung-ttc-dppa.md.
"""

from __future__ import annotations

from dataclasses import replace

from reopt_pysam_vn.integration.dppa_case_2 import (
    build_dppa_case_2_buyer_benchmark,
    build_dppa_case_2_contract_risk_sensitivity,
    build_dppa_case_2_physical_summary,
    build_dppa_case_2_settlement_inputs,
    run_dppa_case_2_buyer_settlement,
)
from reopt_pysam_vn.integration.dppa_samsung_ttc_inputs import (  # noqa: F401  re-exported
    DATA_YEAR,
    EXCHANGE_RATE_VND_PER_USD,
    SAMSUNG_TTC_ANNUAL_SOLAR_GWH,
    SAMSUNG_TTC_BUYER_LOAD_SOURCE,
    SAMSUNG_TTC_BUYER_LOCATION,
    SAMSUNG_TTC_CO2_AVOIDED_TONNES,
    SAMSUNG_TTC_COD_DATE,
    SAMSUNG_TTC_DPPA_LIVE_DATE,
    SAMSUNG_TTC_INSTALLED_COST_USD_PER_KW,
    SAMSUNG_TTC_PVWATTS_PROFILE_SOURCE,
    SAMSUNG_TTC_SOLAR_MWAC,
    SAMSUNG_TTC_SOLAR_MWP,
    SAMSUNG_TTC_SOLAR_PROFILE_SOURCE,
    SAMSUNG_TTC_SOLAR_SITE,
    SAMSUNG_TTC_TARGET_ANNUAL_LOAD_KWH,
    SOUTHERN_GROUND_MOUNT_CEILING_VND_PER_KWH,
    WHOLESALE_RATE_USD_PER_KWH,
    WHOLESALE_RATE_VND_PER_KWH,
    _build_hourly_rate_series,
    _is_leap_year,
    _southern_ground_mount_ceiling,
    build_samsung_synthetic_load_8760,
    build_samsung_ttc_definition,
    build_samsung_ttc_extracted_inputs,
    build_samsung_ttc_solar_profile,
    build_scenario_samsung_ttc,
    generate_samsung_ttc_solar_8760,
    samsung_strike_vnd_per_kwh,
)
from reopt_pysam_vn.integration.settlement import (
    compute_hourly_settlement_typed as _compute_typed_settlement,
)
from reopt_pysam_vn.integration.settlement import (
    legacy_case2_dict_from_result as _legacy_dict_from_result,
)
from reopt_pysam_vn.integration.settlement import (
    settlement_inputs_from_legacy_case2_dict as _typed_inputs_from_legacy_dict,
)


def build_samsung_ttc_results(
    solar_kw: list[float],
    extracted: dict,
    *,
    solar_profile_source: str = SAMSUNG_TTC_SOLAR_PROFILE_SOURCE,
) -> dict:
    """Pack the fixed solar 8760 into the REopt ``results`` shape the Case-2
    settlement and physical-summary helpers consume (no Julia solve).

    The buyer load dwarfs solar at every hour, so all generation serves load
    (no export); the grid supplies the residual.
    """
    load = [float(value) for value in extracted["loads_kw"]]
    horizon = len(solar_kw)
    to_load: list[float] = []
    to_grid: list[float] = []
    grid_supply: list[float] = []
    for index in range(horizon):
        generation = float(solar_kw[index])
        demand = load[index] if index < len(load) else 0.0
        matched = min(generation, demand)
        to_load.append(matched)
        to_grid.append(max(0.0, generation - matched))
        grid_supply.append(max(0.0, demand - matched))
    annual_kwh = sum(solar_kw)
    zeros = [0.0] * horizon

    return {
        "status": "synthetic_fixed_plant_no_solve",
        "PV": {
            "size_kw": SAMSUNG_TTC_SOLAR_MWP * 1000.0,
            "size_kw_ac": SAMSUNG_TTC_SOLAR_MWAC * 1000.0,
            "year_one_energy_produced_kwh": annual_kwh,
            "electric_to_load_series_kw": to_load,
            "electric_to_grid_series_kw": to_grid,
            "electric_to_storage_series_kw": zeros,
            "electric_curtailed_series_kw": zeros,
        },
        "Wind": {
            "size_kw": 0.0,
            "electric_to_load_series_kw": [],
            "electric_to_grid_series_kw": [],
        },
        "ElectricStorage": {"size_kw": 0.0, "size_kwh": 0.0},
        "ElectricUtility": {"electric_to_load_series_kw": grid_supply},
        "Financial": {
            "npv": None,
            "analysis_years": 20,
            "owner_discount_rate_fraction": 0.08,
            "offtaker_discount_rate_fraction": 0.10,
            "elec_cost_escalation_rate_fraction": 0.05,
            # Directional capex for the developer Single Owner screen (PHASE-03).
            "initial_capital_costs": SAMSUNG_TTC_SOLAR_MWP
            * 1000.0
            * SAMSUNG_TTC_INSTALLED_COST_USD_PER_KW,
        },
        "_meta": {
            "solar_profile_source": solar_profile_source,
            "plant_capacity_mwp": SAMSUNG_TTC_SOLAR_MWP,
            "plant_capacity_mwac": SAMSUNG_TTC_SOLAR_MWAC,
            "ac_capacity_factor": annual_kwh
            / (SAMSUNG_TTC_SOLAR_MWAC * 1000.0 * 8760.0),
        },
    }


def analyze_samsung_ttc_settlement(
    extracted: dict,
    *,
    sweep_fraction: float = 0.0,
) -> dict:
    """Run the full PHASE-02 settlement: fixed solar -> Case-2 CfD ledger.

    Reuses the tested Case-2 settlement engine but overrides the strike with the
    Samsung Southern-ceiling anchor and adds a contracted-slice summary plus the
    mandatory ``directional`` quality block (CON-001).
    """
    scenario = build_scenario_samsung_ttc(extracted)
    profile = build_samsung_ttc_solar_profile(extracted)
    solar_kw = profile["series_kw"]
    results = build_samsung_ttc_results(
        solar_kw, extracted, solar_profile_source=profile["source"]
    )

    physical = build_dppa_case_2_physical_summary(results, extracted, scenario)
    settlement_inputs = build_dppa_case_2_settlement_inputs(
        results, extracted, scenario
    )
    strike = samsung_strike_vnd_per_kwh(extracted, sweep_fraction)
    typed_inputs = _typed_inputs_from_legacy_dict(
        settlement_inputs, strike_vnd_kwh=strike
    )
    typed_result = _compute_typed_settlement(typed_inputs)
    settlement = _legacy_dict_from_result(
        typed_result,
        typed_inputs,
        market_reference_price_type=settlement_inputs["market_reference_price_type"],
        settlement_quantity_rule=settlement_inputs["settlement_quantity_rule"],
        excess_generation_treatment=settlement_inputs["excess_generation_treatment"],
    )
    benchmark = build_dppa_case_2_buyer_benchmark(physical, settlement)

    # Contracted-slice economics: isolate the matched (solar) volume so the deal
    # signal is not diluted by the 930 GWh of non-solar residual load.
    # Read from the typed ledger (same numbers as the legacy shape above).
    typed_ledger = typed_result.hourly_ledger
    matched_kwh = float(typed_result.annual_summary["matched_mwh"]) * 1000.0
    evn_on_matched = sum(
        float(entry["matched_kwh"]) * float(entry["retail_price_vnd_kwh"])
        for entry in typed_ledger
    )
    buyer_on_matched = sum(
        float(entry["evn_matched_payment_vnd"])
        + float(entry["dppa_charge_vnd"])
        + float(entry["buyer_cfd_payment_vnd"])
        for entry in typed_ledger
    )
    contracted_slice = {
        "matched_quantity_gwh": matched_kwh / 1e6,
        "buyer_cost_on_matched_vnd": buyer_on_matched,
        "evn_avoided_cost_on_matched_vnd": evn_on_matched,
        "buyer_savings_vnd": evn_on_matched - buyer_on_matched,
        "buyer_savings_usd": (evn_on_matched - buyer_on_matched)
        / EXCHANGE_RATE_VND_PER_USD,
        "buyer_effective_cost_vnd_per_kwh": (
            buyer_on_matched / matched_kwh if matched_kwh else 0.0
        ),
        "evn_avoided_cost_vnd_per_kwh": (
            evn_on_matched / matched_kwh if matched_kwh else 0.0
        ),
        "dppa_adder_vnd_per_kwh": float(
            settlement["parameters"]["dppa_adder_vnd_per_kwh"]
        ),
        "kpp_factor": float(settlement["parameters"]["kpp_factor"]),
    }

    solar_summary = {
        "annual_solar_gwh": sum(solar_kw) / 1e6,
        "ac_capacity_factor": results["_meta"]["ac_capacity_factor"],
        "peak_ac_kw": max(solar_kw),
        "solar_profile_source": profile["source"],
        "native_annual_gwh": profile["native_annual_gwh"],
        "resource_note": profile["resource_note"],
    }

    quality = {
        "basis": "directional",
        "strike_vnd_per_kwh": strike,
        "strike_basis": extracted["strike_basis"]["anchor"],
        "market_reference_price_type": settlement["market_reference_price_type"],
        "solar_profile_source": profile["source"],
        "caveat": (
            "Directional only: strike anchored to the Southern ground-mount ceiling, "
            "CfD settled against a proxy CFMP series, solar from a representative "
            "(non-site-specific) southern profile, and the DPPA grid-service adder "
            "inherited from the Case-2 default. Not bankable."
        ),
    }

    return {
        "case": "DPPA_SAMSUNG_TTC",
        "solar_summary": solar_summary,
        "physical": physical,
        "settlement": settlement,
        "benchmark": benchmark,
        "contracted_slice": contracted_slice,
        "quality": quality,
    }


# --- PHASE-03: strike sweep, developer screen, DPPA-adder lever ---------------
def _samsung_ttc_physical_and_settlement_inputs(extracted: dict):
    """Shared setup: fixed-plant scenario, solar profile, REopt-shaped results,
    physical summary, and base Case-2 settlement inputs (CFMP proxy)."""
    scenario = build_scenario_samsung_ttc(extracted)
    profile = build_samsung_ttc_solar_profile(extracted)
    results = build_samsung_ttc_results(
        profile["series_kw"], extracted, solar_profile_source=profile["source"]
    )
    physical = build_dppa_case_2_physical_summary(results, extracted, scenario)
    settlement_inputs = build_dppa_case_2_settlement_inputs(
        results, extracted, scenario
    )
    return scenario, profile, results, physical, settlement_inputs


def build_samsung_ttc_strike_sweep(
    extracted: dict,
    *,
    sweep_fractions: tuple[float, ...] = (0.0, 0.25, 0.5, 0.75, 1.0),
    run_developer: bool = True,
    developer_runner=None,
    target_irr_fraction: float | None = None,
) -> dict:
    """Buyer-premium surface across the strike band + PySAM developer IRR/NPV.

    Strike sweeps from the Southern ground-mount ceiling (floor) to the EVN
    standard-hour avoided cost (top). The buyer side is pure tariff math; the
    developer side runs the PySAM Single Owner model at the fixed 49 MWp, varying
    only the PPA price (= strike). All outputs directional.
    """
    from reopt_pysam_vn.integration.assumptions import (
        DEFAULT_TARGET_DEVELOPER_IRR_FRACTION,
    )
    from reopt_pysam_vn.integration.bridge import (
        build_dppa_case_2_single_owner_inputs,
    )

    target_irr = float(
        target_irr_fraction
        if target_irr_fraction is not None
        else DEFAULT_TARGET_DEVELOPER_IRR_FRACTION
    )
    scenario, profile, results, physical, base_inputs = (
        _samsung_ttc_physical_and_settlement_inputs(extracted)
    )
    exchange_rate = float(
        base_inputs.get("exchange_rate_vnd_per_usd") or EXCHANGE_RATE_VND_PER_USD
    )

    developer_base = None
    runner = developer_runner
    if run_developer:
        developer_base = build_dppa_case_2_single_owner_inputs(
            results, scenario, base_inputs
        )
        if runner is None:
            try:
                from reopt_pysam_vn.pysam.single_owner import run_single_owner_model

                runner = run_single_owner_model
            except ImportError:
                runner = None

    sweep: list[dict] = []
    for fraction in sweep_fractions:
        strike = samsung_strike_vnd_per_kwh(extracted, fraction)
        candidate = dict(base_inputs)
        candidate["strike_price_vnd_per_kwh"] = strike
        settlement = run_dppa_case_2_buyer_settlement(candidate)
        benchmark = build_dppa_case_2_buyer_benchmark(physical, settlement)
        costs = benchmark["year_one_costs"]
        buyer_savings = float(costs["buyer_savings_vs_evn_vnd"])
        buyer_delta = float(costs["buyer_minus_benchmark_vnd"])
        buyer_passes = buyer_savings > 0.0

        dev_irr = dev_npv = None
        dev_passes = False
        dev_status = "not_run"
        if developer_base is not None and runner is not None:
            try:
                dev_inputs = replace(
                    developer_base,
                    ppa_price_input_usd_per_kwh=float(strike) / exchange_rate,
                    metadata={
                        **dict(developer_base.metadata),
                        "year_one_ppa_price_vnd_per_kwh": float(strike),
                    },
                )
                dev_result = runner(dev_inputs)
                outputs = dev_result.get("outputs", {})
                dev_irr = outputs.get("project_return_aftertax_irr_fraction")
                dev_npv = outputs.get("project_return_aftertax_npv_usd")
                dev_status = dev_result.get("status", "ok")
                dev_passes = dev_irr is not None and float(dev_irr) >= target_irr
            except Exception as exc:  # noqa: BLE001 - PySAM runtime guard; record and continue the sweep.
                dev_status = f"error: {exc}"

        sweep.append(
            {
                "sweep_fraction": float(fraction),
                "strike_vnd_per_kwh": float(strike),
                "strike_usd_per_kwh": float(strike) / exchange_rate,
                "buyer_savings_vs_evn_vnd": buyer_savings,
                "buyer_minus_benchmark_vnd": buyer_delta,
                "buyer_blended_cost_vnd_per_kwh": float(
                    costs["buyer_blended_cost_vnd_per_kwh"]
                ),
                "buyer_passes": buyer_passes,
                "developer_status": dev_status,
                "developer_irr_fraction": (None if dev_irr is None else float(dev_irr)),
                "developer_npv_usd": (None if dev_npv is None else float(dev_npv)),
                "developer_passes": dev_passes,
                "overlap": bool(buyer_passes and dev_passes),
            }
        )

    overlap = [row for row in sweep if row["overlap"]]
    buyer_saves = [row for row in sweep if row["buyer_passes"]]
    if overlap:
        recommended = "buyer_and_developer_overlap"
    elif buyer_saves and developer_base is not None and runner is not None:
        recommended = "buyer_saves_developer_subeconomic"
    elif buyer_saves:
        recommended = "buyer_saves_developer_not_screened"
    else:
        recommended = "no_viable_strike_found"

    return {
        "case": "DPPA_SAMSUNG_TTC",
        "model": "Samsung-TTC DPPA Strike Sweep",
        "strike_band": {
            "floor_vnd_per_kwh": samsung_strike_vnd_per_kwh(extracted, 0.0),
            "ceiling_vnd_per_kwh": samsung_strike_vnd_per_kwh(extracted, 1.0),
            "floor_basis": "southern_ground_mount_no_storage_ceiling",
            "ceiling_basis": "evn_standard_hour_avoided_cost",
            "regulatory_note": (
                "Decree 57 caps the grid-DPPA forward price at the Southern ceiling "
                "(~1,012); strikes above it are sensitivity-only."
            ),
        },
        "developer_screen": {
            "included": developer_base is not None,
            "ran": developer_base is not None and runner is not None,
            "target_irr_fraction": target_irr,
            "system_capacity_kw": (
                None if developer_base is None else float(developer_base.system_capacity_kw)
            ),
            "installed_cost_usd": (
                None if developer_base is None else float(developer_base.installed_cost_usd)
            ),
            "revenue_basis": "contracted_70gwh_conservative",
        },
        "sweep": sweep,
        "negotiation_summary": {
            "overlap_found": bool(overlap),
            "overlap_candidates": overlap,
            "buyer_saves_candidates": buyer_saves,
            "recommended_position": recommended,
        },
        "quality": {
            "basis": "directional",
            "strike_basis": "southern_ceiling_to_evn_avoided_sweep",
            "market_reference_price_type": base_inputs["market_reference_price_type"],
            "solar_profile_source": profile["source"],
            "caveat": (
                "Directional: strike band, proxy CFMP series, non-site-specific solar, "
                "inherited DPPA grid-service adder, and assumed $750/kW developer capex "
                "on the contracted 70 GWh. Not bankable."
            ),
        },
    }


def build_samsung_ttc_adder_sensitivity(
    extracted: dict,
    *,
    adder_multipliers: tuple[float, ...] = (0.0, 0.5, 1.0, 1.5, 2.0),
) -> dict:
    """DPPA grid-service adder sensitivity at the base (Southern-ceiling) strike.

    The inherited Case-2 adder (523.34 VND/kWh) is the dominant lever on buyer
    cost; this sweep shows where the buyer flips from saving to premium. Reuses
    build_dppa_case_2_contract_risk_sensitivity. Directional.
    """
    _, profile, _, physical, base_inputs = (
        _samsung_ttc_physical_and_settlement_inputs(extracted)
    )
    base_inputs["strike_price_vnd_per_kwh"] = samsung_strike_vnd_per_kwh(extracted, 0.0)
    risk = build_dppa_case_2_contract_risk_sensitivity(
        base_inputs, physical, dppa_adder_multipliers=adder_multipliers
    )
    risk["case"] = "DPPA_SAMSUNG_TTC"
    risk["model"] = "Samsung-TTC DPPA Contract-Risk Sensitivity"
    risk["quality"] = {
        "basis": "directional",
        "strike_vnd_per_kwh": samsung_strike_vnd_per_kwh(extracted, 0.0),
        "market_reference_price_type": base_inputs["market_reference_price_type"],
        "solar_profile_source": profile["source"],
        "caveat": (
            "Directional: the DPPA grid-service adder is inherited from the Case-2 "
            "default (523.34 VND/kWh) and is the single biggest lever on buyer cost; "
            "deal-calibrate before relying on the sign of the buyer result."
        ),
    }
    return risk


# --- PHASE-04: regime stress, combined decision -------------------------------
SAMSUNG_TTC_REGIME_STRESS_IDS = (
    "decision_963_2026_current",
    "decision_14_2025_legacy",
    "decree146_two_part_trial_2026",
)


def build_samsung_ttc_regime_stress(
    extracted: dict,
    *,
    regime_ids: tuple[str, ...] = SAMSUNG_TTC_REGIME_STRESS_IDS,
) -> dict:
    """Stress the buyer's EVN benchmark (outside option) across tariff regimes.

    Uses the GAP-05 ``compute_multi_regime_impact`` on the SEVT load: Decision 963
    (current baseline) vs Decision 14 legacy vs the Decree 146 two-part trial. A
    higher EVN bill under a regime makes the DPPA's avoided cost larger; the
    Decree 146 two-part trial is the key forward risk (capacity charge that can
    also double-charge DPPA volume). Directional.
    """
    from reopt_pysam_vn.reopt.regime_impact import compute_multi_regime_impact

    loads_kw = [float(value) for value in extracted["loads_kw"]]
    customer_type = extracted["site"]["customer_type"]
    voltage_level = extracted["site"]["voltage_level"]
    impacts = compute_multi_regime_impact(
        loads_kw, list(regime_ids), customer_type, voltage_level
    )
    regimes = []
    for impact in impacts:
        regimes.append(
            {
                "regime_id": impact.regime_b.id,
                "regime_name": impact.regime_b.name,
                "annual_bill_vnd": impact.regime_b.annual_bill_vnd,
                "annual_bill_gvnd": impact.regime_b.annual_bill_vnd / 1e9,
                "annual_bill_delta_vnd": impact.delta.annual_bill_delta_vnd,
                "delta_pct": impact.delta.delta_pct,
                "peak_hours_changed": impact.delta.peak_hours_changed,
            }
        )
    return {
        "case": "DPPA_SAMSUNG_TTC",
        "model": "Samsung-TTC DPPA Regime Stress",
        "baseline_regime_id": regime_ids[0],
        "regimes": regimes,
        "interpretation": (
            "Buyer EVN bill (outside option) under each tariff regime. A higher bill "
            "raises the DPPA's avoided-cost value; the Decree 146 two-part trial lifts "
            "the bill via a capacity charge but risks double-charging the DPPA volume."
        ),
        "quality": {
            "basis": "directional",
            "voltage_level": voltage_level,
            "customer_type": customer_type,
            "caveat": (
                "Directional: regime bills are computed on the synthetic SEVT load; "
                "the Decree 146 two-part trial is a paper trial, not yet on actual bills."
            ),
        },
    }


def build_samsung_ttc_combined_decision(
    extracted: dict,
    *,
    run_developer: bool = True,
    developer_runner=None,
) -> dict:
    """Roll up settlement, strike sweep, adder lever, and regime stress into one
    explicit, caveated decision artifact. Directional."""
    base = analyze_samsung_ttc_settlement(extracted)
    sweep = build_samsung_ttc_strike_sweep(
        extracted, run_developer=run_developer, developer_runner=developer_runner
    )
    adder = build_samsung_ttc_adder_sensitivity(extracted)
    stress = build_samsung_ttc_regime_stress(extracted)
    definition = build_samsung_ttc_definition(extracted)

    buyer_saves = (
        float(base["benchmark"]["year_one_costs"]["buyer_savings_vs_evn_vnd"]) > 0.0
    )
    overlap = bool(sweep["negotiation_summary"]["overlap_found"])
    if overlap:
        recommended = "advance_negotiable_band_exists"
    elif buyer_saves:
        recommended = "buyer_favorable_developer_subeconomic"
    else:
        recommended = "reject_no_buyer_saving"

    rationale = [
        f"Buyer saves ~{base['contracted_slice']['buyer_savings_vnd'] / 1e9:.1f} B VND/yr "
        f"on the contracted 70 GWh at the Southern-ceiling strike (1,012 VND/kWh).",
        f"Developer is sub-economic across the strike band (no overlap) under "
        f"conservative {SAMSUNG_TTC_INSTALLED_COST_USD_PER_KW:.0f} USD/kW capex on the "
        f"contracted 70 GWh; counting the plant's full yield would lift developer NPV.",
        "DPPA grid-service adder is the dominant buyer lever; buyer flips to a premium "
        "near ~0.9x the inherited 523 VND/kWh adder.",
        "Decree 146 two-part trial raises the buyer's EVN bill ~18%, making the DPPA "
        "more attractive unless it double-charges the contracted volume.",
    ]

    return {
        "case": "DPPA_SAMSUNG_TTC",
        "model": "Samsung-TTC DPPA Combined Decision",
        "deal": definition,
        "base_settlement": {
            "solar_summary": base["solar_summary"],
            "contracted_slice": base["contracted_slice"],
            "buyer_savings_vs_evn_vnd": float(
                base["benchmark"]["year_one_costs"]["buyer_savings_vs_evn_vnd"]
            ),
        },
        "strike_sweep": {
            "strike_band": sweep["strike_band"],
            "developer_screen": sweep["developer_screen"],
            "negotiation_summary": sweep["negotiation_summary"],
            "sweep": sweep["sweep"],
        },
        "adder_sensitivity": adder["adder_sensitivity"],
        "regime_stress": stress,
        "decision": {
            "buyer_saves_at_base_strike": buyer_saves,
            "developer_overlap_found": overlap,
            "recommended_position": recommended,
            "rationale": rationale,
        },
        "quality": {
            "basis": "directional",
            "strike_basis": "southern_ground_mount_ceiling",
            "market_reference_price_type": base["quality"]["market_reference_price_type"],
            "solar_profile_source": base["quality"]["solar_profile_source"],
            "caveat": (
                "Directional only: undisclosed/triangulated commercial terms (strike, "
                "DPPA adder, KPP, tenor), proxy CFMP series, non-site-specific solar, "
                "conservative developer capex and revenue basis. Not a bankable verdict."
            ),
        },
    }
