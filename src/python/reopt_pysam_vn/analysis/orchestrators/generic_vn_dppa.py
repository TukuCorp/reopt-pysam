"""Generic Vietnamese DPPA fallback orchestrator (PHASE-05, S3).

Assembles a ``directional``-flagged offsite/DPPA result for any ``DealConfig``
that has no bespoke orchestrator registered. The building blocks are the tested,
deal-agnostic components: hourly settlement, contract terms resolved from the
policy data layer, strike sweep, the shared market-reference series, and a
generation profile that prefers an explicit upload, then a cached PVWatts
resource, then a deterministic synthetic shape (never fetching over the network).

Every result is flagged ``quality.basis == "directional"`` and carries the
resolved ``market_reference_price_type`` and ``solar_profile_source`` so a
reader knows exactly what was computed and from what.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from reopt_pysam_vn.analysis.developer_finance import (
    DeveloperFinanceSpec,
    run_developer_finance,
)
from reopt_pysam_vn.analysis.offsite_dppa import OrchestratorContext, OrchestratorInputError
from reopt_pysam_vn.analysis.types import DealConfig
from reopt_pysam_vn.common.series import reopt_delivered_energy_series
from reopt_pysam_vn.integration.settlement import (
    ContractParams,
    HourlySeries,
    MarketReference,
    build_settlement_inputs,
    compute_buyer_benchmark_typed,
    compute_hourly_settlement_typed,
    resolve_market_reference,
    run_strike_sweep_typed,
)
from reopt_pysam_vn.pysam.generation_profile import (
    SOURCE_EXTRACTED,
    ArrayConfig,
    calibrate_to_target,
    pad_to_8760,
    resolve_generation_profile,
)

__all__ = [
    "build_generic_generation_profile",
    "build_generic_offsite_artifact",
]

_HOURS = 8760
_DEFAULT_REGIME_ID = "decision_963_2026_current"
_MODEL = "generic_vn_dppa_offsite_artifact"


# The generation ladder — the shape resolution, the PVWatts adapter, the
# synthetic shape and this calibration — now lives in one module. These names
# are kept as re-exports because the orchestrator tests reach for them directly.
_pad_to_8760 = pad_to_8760
_calibrate_to_target = calibrate_to_target



def _array_config(deal_config: DealConfig, site_latitude: float | None) -> tuple[int, float]:
    """Return (array_type, tilt_degrees) for the deal's plant.mounting."""
    mounting = (deal_config.plant or {}).get("mounting", "fixed_open_rack")
    if mounting == "fixed_roof":
        return 1, float(site_latitude) if site_latitude is not None else 0.0
    if mounting == "single_axis_tracking":
        return 2, 0.0
    # default fixed_open_rack
    return 0, float(site_latitude) if site_latitude is not None else 0.0


def _dc_capacity_kw(deal_config: DealConfig) -> float | None:
    plant = deal_config.plant or {}
    capacity_mwac = plant.get("capacity_mwac")
    if capacity_mwac is not None:
        return float(capacity_mwac) * 1000.0 * 1.2
    annual_solar_gwh = (deal_config.contract or {}).get("annual_solar_gwh")
    if annual_solar_gwh is not None:
        # Nominal 1500 kWh/kWp/year capacity factor -> a defensible default size.
        return float(annual_solar_gwh) * 1e6 / 1500.0
    return None


def build_generic_generation_profile(
    extracted: dict[str, Any], deal_config: DealConfig
) -> dict[str, Any]:
    """Resolve an 8760 generation profile per S3 step 2 / ASM-006.

    Thin over ``pysam.generation_profile``: this function owns only what is
    deal-config-specific — the array configuration derived from ``mounting`` and
    site latitude, the DC sizing rule, and this orchestrator's published
    ``source`` label. The ladder itself lives behind one interface.
    """
    site = extracted.get("site", {}) or {}
    raw_lat = site.get("latitude")
    raw_lon = site.get("longitude")
    site_lat = float(raw_lat) if raw_lat is not None else None
    site_lon = float(raw_lon) if raw_lon is not None else None
    have_site = site_lat is not None and site_lon is not None

    dc_kw = _dc_capacity_kw(deal_config)
    array_type, tilt = _array_config(deal_config, site_lat)

    annual_solar_gwh = (deal_config.contract or {}).get("annual_solar_gwh")
    target_kwh = float(annual_solar_gwh) * 1e6 if annual_solar_gwh is not None else None
    capacity_mwac = (deal_config.plant or {}).get("capacity_mwac")
    cap_kw = float(capacity_mwac) * 1000.0 if capacity_mwac is not None else None

    profile = resolve_generation_profile(
        extracted_series=extracted.get("generation_kw"),
        target_kwh=target_kwh,
        cap_kw=cap_kw,
        system_capacity_kw_dc=dc_kw,
        array=ArrayConfig(array_type=array_type, tilt_degrees=tilt),
        use_pvwatts=have_site,
        pvwatts_skip_reason=(
            None if have_site else "site latitude/longitude not supplied, so PVWatts cannot run"
        ),
        site_latitude=site_lat,
        site_longitude=site_lon,
    )

    source = (
        "extracted_generation_kw" if profile.source == SOURCE_EXTRACTED else profile.source
    )
    return {
        "series_kw": profile.series_kw,
        "source": source,
        "calibrated_to_gwh": profile.calibrated_to_gwh,
        "provenance": profile.provenance,
        "warnings": profile.warnings,
    }



def _contract_mode(deal_config: DealConfig) -> str:
    mechanism = (deal_config.contract or {}).get("settlement_mechanism")
    if mechanism in ("financial_cfd", "virtual"):
        return "virtual_cfd"
    return "private_wire"


def _resolve_strike_vnd_kwh(
    extracted: dict[str, Any],
    deal_config: DealConfig,
    *,
    weighted_evn_vnd_per_kwh: float | None = None,
) -> float:
    contract = deal_config.contract or {}
    strike = contract.get("strike_vnd_per_kwh")
    if strike is not None:
        return float(strike)
    discount = contract.get("strike_discount_fraction")
    if discount is not None:
        if weighted_evn_vnd_per_kwh is None:
            raise OrchestratorInputError(
                "contract['strike_discount_fraction'] requires a weighted EVN tariff price."
            )
        return float(weighted_evn_vnd_per_kwh) * (1.0 - float(discount))
    weighted = (extracted.get("benchmark") or {}).get("weighted_evn_price_vnd_per_kwh")
    if weighted is not None:
        return float(weighted)
    raise OrchestratorInputError(
        "generic offsite analysis needs a strike price; set "
        "deal_config.contract['strike_vnd_per_kwh'], "
        "deal_config.contract['strike_discount_fraction'], or supply "
        "extracted['benchmark']['weighted_evn_price_vnd_per_kwh']."
    )


def _resolve_tariff_series(
    extracted: dict[str, Any],
    deal_config: DealConfig,
    vn: Any,
) -> list[float]:
    tariff = (extracted.get("evn_tariff") or {}).get("tou_energy_rates_vnd_per_kwh")
    if isinstance(tariff, list):
        return _pad_to_8760(tariff)

    contract = deal_config.contract or {}
    if contract.get("tariff_source") == "extracted_assumptions":
        from reopt_pysam_vn.reopt.preprocess import build_tou_series_from_rates

        assumptions = extracted.get("assumptions")
        if not isinstance(assumptions, dict):
            raise OrchestratorInputError(
                "contract['tariff_source'] == 'extracted_assumptions' requires extracted['assumptions']."
            )
        required = (
            "tariff_peak_vnd_per_kwh",
            "tariff_standard_vnd_per_kwh",
            "tariff_offpeak_vnd_per_kwh",
        )
        missing = [key for key in required if key not in assumptions or assumptions[key] is None]
        if missing:
            raise OrchestratorInputError(
                "extracted['assumptions'] missing tariff rate(s): " + ", ".join(missing)
            )
        tariff_regime_id = str(
            contract.get("tariff_regime_id") or contract.get("regime_id") or _DEFAULT_REGIME_ID
        )
        data_year = int(extracted.get("data_year") or 2024)
        return _pad_to_8760(
            build_tou_series_from_rates(
                vn,
                peak_vnd_per_kwh=float(assumptions["tariff_peak_vnd_per_kwh"]),
                standard_vnd_per_kwh=float(assumptions["tariff_standard_vnd_per_kwh"]),
                offpeak_vnd_per_kwh=float(assumptions["tariff_offpeak_vnd_per_kwh"]),
                regime_id=tariff_regime_id,
                year=data_year,
            )
        )

    raise OrchestratorInputError(
        "generic offsite analysis needs extracted['evn_tariff']['tou_energy_rates_vnd_per_kwh'] "
        "(an hourly EVN retail series in VND/kWh)."
    )


def _scale_market_series(raw: list[Any], units: str) -> list[float]:
    padded = _pad_to_8760([float(v) for v in raw])
    if units == "vnd_per_kwh":
        return padded
    if units == "vnd_per_mwh":
        return [v / 1_000.0 for v in padded]
    raise OrchestratorInputError(
        f"unsupported market_price_units {units!r}; expected 'vnd_per_kwh' or 'vnd_per_mwh'."
    )


def _resolve_market_and_energy_prices(
    extracted: dict[str, Any],
    deal_config: DealConfig,
    tariff_kw: list[float],
    vn: Any,
) -> tuple[MarketReference, list[float] | None]:
    contract = deal_config.contract or {}
    settlement_src = contract.get("settlement_price_source")
    energy_src = contract.get("energy_price_source")
    if settlement_src or energy_src:
        units = str(contract.get("market_price_units") or "vnd_per_mwh")
        key_for = {"fmp": "fmp_vnd_per_mwh", "cfmp": "cfmp_vnd_per_mwh"}
        settle_name = str(settlement_src or "fmp")
        if settle_name not in key_for:
            raise OrchestratorInputError(f"unknown settlement_price_source {settle_name!r}")
        raw_settle = extracted.get(key_for[settle_name])
        if not isinstance(raw_settle, list) or not raw_settle:
            raise OrchestratorInputError(
                f"missing required market series extracted[{key_for[settle_name]!r}]"
            )
        settle_series = _scale_market_series(raw_settle, units)
        market = MarketReference(
            series_vnd_per_kwh=HourlySeries(values=tuple(settle_series)),
            reference_type="fmp" if settle_name == "fmp" else "cfmp",
            proxy_fraction_of_evn=None,
            method=f"extracted_{settle_name}_{units}",
            notes=(f"{settle_name.upper()} series supplied in {units}.",),
        )
        energy_series: list[float] | None = None
        if energy_src:
            energy_name = str(energy_src)
            if energy_name not in key_for:
                raise OrchestratorInputError(f"unknown energy_price_source {energy_name!r}")
            raw_energy = extracted.get(key_for[energy_name])
            if not isinstance(raw_energy, list) or not raw_energy:
                raise OrchestratorInputError(
                    f"missing required market series extracted[{key_for[energy_name]!r}]"
                )
            energy_series = _scale_market_series(raw_energy, units)
        return market, energy_series

    benchmark_block = extracted.get("benchmark") or {}
    market = resolve_market_reference(
        retail_vnd_per_kwh=tariff_kw,
        cfmp_vnd_per_mwh=extracted.get("cfmp_vnd_per_mwh"),
        fmp_vnd_per_mwh=extracted.get("fmp_vnd_per_mwh"),
        weighted_evn_price_vnd_per_kwh=benchmark_block.get("weighted_evn_price_vnd_per_kwh"),
        wholesale_rate_vnd_per_kwh=benchmark_block.get("wholesale_rate_vnd_per_kwh"),
        vn=vn,
    )
    return market, None


def _buyer_bill_dict(
    loads_kw: list[float],
    delivered_kw: list[float],
    tariff_kw: list[float],
    market: MarketReference,
    params: ContractParams,
    exchange_rate_vnd_per_usd: float,
    energy_price_kw: list[float] | None,
) -> dict[str, Any]:
    inputs = build_settlement_inputs(
        loads_kw=loads_kw,
        generation_kw=delivered_kw,
        tariff_vnd_per_kwh=tariff_kw,
        market=market,
        contract=params,
        exchange_rate_vnd_per_usd=exchange_rate_vnd_per_usd,
        energy_price_vnd_per_kwh=energy_price_kw,
    )
    year = compute_hourly_settlement_typed(inputs).annual_summary
    evn = sum(kw * rate for kw, rate in zip(loads_kw, tariff_kw))
    matched = float(year["matched_mwh"]) * 1000.0
    extra = float(year["buyer_cost_vnd"]) - evn
    return {
        "load_kwh": sum(loads_kw),
        "matched_kwh": matched,
        "bill_vnd": float(year["buyer_cost_vnd"]),
        "evn_bill_vnd": evn,
        "extra_cost_vnd": extra,
        "extra_cost_fraction": extra / evn if evn else 0.0,
        "break_even_strike_vnd": params.strike_vnd_kwh - extra / matched if matched else None,
    }


def _run_buyer_sensitivities(
    specs: list[dict[str, Any]],
    *,
    loads_kw: list[float],
    delivered_kw: list[float],
    tariff_kw: list[float],
    market: MarketReference,
    base_params: ContractParams,
    exchange_rate_vnd_per_usd: float,
    energy_price_kw: list[float] | None,
    vn: Any,
) -> dict[str, dict[str, Any]]:
    from dataclasses import replace

    from reopt_pysam_vn.reopt.preprocess import build_evn_tou_series_vnd_per_kwh

    out: dict[str, dict[str, Any]] = {}
    for entry in specs:
        name = str(entry["name"])
        kind = str(entry["kind"])
        if kind == "volume_loss":
            divisor = float(entry["loss_divisor"])
            scaled = [kwh / divisor for kwh in delivered_kw]
            out[name] = {
                "strike_vnd_per_kwh": base_params.strike_vnd_kwh,
                **_buyer_bill_dict(
                    loads_kw,
                    scaled,
                    tariff_kw,
                    market,
                    base_params,
                    exchange_rate_vnd_per_usd,
                    energy_price_kw,
                ),
            }
        elif kind == "tariff_regime":
            alt_tariff = build_evn_tou_series_vnd_per_kwh(
                vn,
                customer_type=str(entry["customer_type"]),
                voltage_level=str(entry["voltage_level"]),
                regime_id=str(entry.get("regime_id") or _DEFAULT_REGIME_ID),
                year=int(entry.get("year") or 2024),
            )
            alt_avg = sum(kw * rate for kw, rate in zip(loads_kw, alt_tariff)) / sum(loads_kw)
            discount = float(entry["strike_discount_fraction"])
            alt_strike = alt_avg * (1.0 - discount)
            alt_params = replace(base_params, strike_vnd_kwh=alt_strike)
            out[name] = {
                "evn_average_vnd_per_kwh": alt_avg,
                "strike_vnd_per_kwh": alt_strike,
                **_buyer_bill_dict(
                    loads_kw,
                    delivered_kw,
                    alt_tariff,
                    market,
                    alt_params,
                    exchange_rate_vnd_per_usd,
                    energy_price_kw,
                ),
            }
        else:
            raise OrchestratorInputError(f"unknown buyer sensitivity kind {kind!r}")
    return out


def build_generic_offsite_artifact(
    extracted: dict[str, Any], ctx: OrchestratorContext
) -> dict[str, Any]:
    """Assemble the generic offsite result in the ``OffsiteDppaResult`` block
    vocabulary per S3.

    Speaks the declared orchestrator contract. Supports both directional
    deals (without REopt results or developer finance) and REopt-backed deals
    with optional PySAM Single Owner developer screening and strike search.
    """
    deal_config = ctx.deal_config

    loads_kw = extracted.get("loads_kw")
    if not isinstance(loads_kw, list) or len(loads_kw) != _HOURS:
        raise OrchestratorInputError(
            f"generic offsite analysis needs extracted['loads_kw'] with exactly 8760 "
            f"values; got {len(loads_kw) if isinstance(loads_kw, list) else type(loads_kw).__name__}."
        )
    loads_float = [float(v) for v in loads_kw]

    from reopt_pysam_vn.common.assumptions import exchange_rate as _resolve_fx
    from reopt_pysam_vn.reopt.preprocess import load_vietnam_data

    vn = load_vietnam_data()
    tariff_kw = _resolve_tariff_series(extracted, deal_config, vn)
    total_load = sum(loads_float)
    weighted_evn = (
        sum(kw * rate for kw, rate in zip(loads_float, tariff_kw)) / total_load
        if total_load
        else 0.0
    )

    plant_cfg = deal_config.plant or {}
    reopt_summary: dict[str, Any] | None = None
    if plant_cfg.get("generation_source") == "reopt_results":
        if ctx.results is None:
            raise OrchestratorInputError(
                "plant['generation_source'] == 'reopt_results' requires `results` (a REopt solve output)."
            )
        pv_block = ctx.results.get("PV")
        if not isinstance(pv_block, dict):
            raise OrchestratorInputError("REopt `results` missing required 'PV' block.")
        bess_block = ctx.results.get("ElectricStorage") or {}
        if "size_kw" not in pv_block or pv_block["size_kw"] is None:
            raise OrchestratorInputError("REopt `results['PV']` missing required field 'size_kw'.")
        pv_kw = float(pv_block["size_kw"])
        bess_kw = float(bess_block.get("size_kw") or 0.0)
        bess_kwh = float(bess_block.get("size_kwh") or 0.0)
        sizes = {"pv_kw": pv_kw, "bess_kw": bess_kw, "bess_kwh": bess_kwh}
        if pv_kw < 1.0:
            return {
                "case": deal_config.case,
                "model": _MODEL,
                "deal": {"case": deal_config.case, "sizes": sizes},
                "base_settlement": {},
                "strike_sweep": {},
                "adder_sensitivity": {},
                "regime_stress": {},
                "decision": {"plant_built": False},
                "quality": {
                    "basis": "reopt_zero_plant",
                    "orchestrator": "generic_vn_dppa",
                    "solar_profile_source": "reopt_results",
                    "warnings": ["REopt solve selected less than 1 kW of PV; no plant built."],
                },
                "case_summary": {"sizes": sizes},
            }

        if pv_block.get("year_one_energy_produced_kwh") is None:
            raise OrchestratorInputError(
                "REopt `results['PV']` missing required field 'year_one_energy_produced_kwh'."
            )
        fin_block = ctx.results.get("Financial")
        if not isinstance(fin_block, dict) or fin_block.get("npv") is None:
            raise OrchestratorInputError(
                "REopt `results['Financial']` missing required field 'npv'."
            )

        raw_delivered = reopt_delivered_energy_series(ctx.results)
        first_year = 1.0
        if plant_cfg.get("undo_reopt_degradation"):
            if pv_block.get("annual_energy_produced_kwh") is None:
                raise OrchestratorInputError(
                    "REopt `results['PV']` missing required field 'annual_energy_produced_kwh' "
                    "for undo_reopt_degradation."
                )
            year_one = float(pv_block["year_one_energy_produced_kwh"])
            annual = float(pv_block["annual_energy_produced_kwh"])
            if annual <= 0.0:
                raise OrchestratorInputError(
                    f"REopt `results['PV']['annual_energy_produced_kwh']` must be positive, got {annual}."
                )
            first_year = year_one / annual
            generation_kw = [min(kw * first_year, used) for kw, used in zip(raw_delivered, loads_float)]
        else:
            generation_kw = raw_delivered

        reopt_summary = {
            "sizes": sizes,
            "solar_made_kwh": float(pv_block["year_one_energy_produced_kwh"]),
            "delivered_kwh": sum(generation_kw),
            "through_battery_kwh": first_year * sum(bess_block.get("storage_to_load_series_kw") or [0.0]),
            "npv_to_a_self_owner_usd": float(fin_block["npv"]),
        }
        generation_source = "reopt_results"
        generation_warnings: list[str] = []
        provenance: dict[str, Any] = {}
    else:
        generation = build_generic_generation_profile(extracted, deal_config)
        generation_kw = generation["series_kw"]
        generation_source = str(generation["source"])
        generation_warnings = list(generation.get("warnings", []))
        provenance = dict(generation.get("provenance", {}))

    market, energy_price_kw = _resolve_market_and_energy_prices(extracted, deal_config, tariff_kw, vn)
    market_type = market.reference_type

    contract_cfg = deal_config.contract or {}
    regime_id = str(contract_cfg.get("regime_id") or _DEFAULT_REGIME_ID)
    mode = _contract_mode(deal_config)
    strike_vnd_kwh = _resolve_strike_vnd_kwh(
        extracted, deal_config, weighted_evn_vnd_per_kwh=weighted_evn
    )
    overrides: dict[str, Any] = {
        "excess_treatment": str(contract_cfg.get("excess_treatment") or "export_at_surplus"),
    }
    dppa_adder = contract_cfg.get("dppa_adder_vnd_per_kwh")
    if dppa_adder is not None:
        overrides["dppa_adder_vnd_kwh"] = float(dppa_adder)
    kpp_pct = contract_cfg.get("kpp_pct")
    if kpp_pct is not None:
        overrides["kpp_pct"] = float(kpp_pct)
    params = ContractParams.from_regime(
        regime_id, mode=mode, strike_vnd_kwh=strike_vnd_kwh, vn=vn, **overrides
    )

    caller_fx = (deal_config.finance or {}).get("exchange_rate_vnd_per_usd")
    fx = _resolve_fx(
        vn,
        caller_value=float(caller_fx) if caller_fx is not None else None,
        extracted=extracted,
    )

    inputs = build_settlement_inputs(
        loads_kw=loads_float,
        generation_kw=generation_kw,
        tariff_vnd_per_kwh=tariff_kw,
        market=market,
        contract=params,
        exchange_rate_vnd_per_usd=fx,
        energy_price_vnd_per_kwh=energy_price_kw,
    )
    settlement = compute_hourly_settlement_typed(inputs)
    typed_benchmark = compute_buyer_benchmark_typed(inputs)
    benchmark = {
        "evn_only_cost_vnd": typed_benchmark.evn_only_cost_vnd,
        "total_load_kwh": typed_benchmark.total_load_kwh,
        "blended_rate_vnd_kwh": typed_benchmark.benchmark_blended_cost_vnd_per_kwh,
    }
    savings = benchmark["evn_only_cost_vnd"] - settlement.annual_summary["buyer_cost_vnd"]
    annual_summary = dict(settlement.annual_summary)
    annual_summary["buyer_savings_vs_evn_vnd"] = savings

    matched_kwh = float(annual_summary["matched_mwh"]) * 1000.0
    extra_cost = -savings
    buyer_summary: dict[str, Any] = {
        "load_kwh": total_load,
        "matched_kwh": matched_kwh,
        "bill_vnd": float(annual_summary["buyer_cost_vnd"]),
        "evn_bill_vnd": float(benchmark["evn_only_cost_vnd"]),
        "extra_cost_vnd": extra_cost,
        "extra_cost_fraction": extra_cost / benchmark["evn_only_cost_vnd"] if benchmark["evn_only_cost_vnd"] else 0.0,
        "break_even_strike_vnd": strike_vnd_kwh - extra_cost / matched_kwh if matched_kwh else None,
    }

    buyer_sens_specs = contract_cfg.get("buyer_sensitivities") or []
    buyer_sens = (
        _run_buyer_sensitivities(
            buyer_sens_specs,
            loads_kw=loads_float,
            delivered_kw=generation_kw,
            tariff_kw=tariff_kw,
            market=market,
            base_params=params,
            exchange_rate_vnd_per_usd=fx,
            energy_price_kw=energy_price_kw,
            vn=vn,
        )
        if buyer_sens_specs
        else {}
    )

    developer_block: dict[str, Any] = {}
    finance_cfg = deal_config.finance or {}
    if ctx.run_developer and finance_cfg.get("developer_model") == "single_owner":
        try:
            spec = DeveloperFinanceSpec.from_dict(finance_cfg)
        except (ValueError, TypeError) as exc:
            raise OrchestratorInputError(str(exc)) from exc
        if reopt_summary is not None:
            pv_kw_for_dev = float(reopt_summary["sizes"]["pv_kw"])
            bess_kwh_for_dev = float(reopt_summary["sizes"]["bess_kwh"])
        else:
            raw_mwp = plant_cfg.get("capacity_mwp")
            if raw_mwp is None or float(raw_mwp) <= 0.0:
                raise OrchestratorInputError(
                    "finance['developer_model'] == 'single_owner' without REopt results "
                    "requires a positive plant['capacity_mwp']."
                )
            pv_kw_for_dev = float(raw_mwp) * 1000.0
            bess_kwh_for_dev = float(plant_cfg.get("bess_energy_mwh") or 0.0) * 1000.0
        matched_delivery_kw = [min(gen, load) for gen, load in zip(generation_kw, loads_float)]
        developer_block = run_developer_finance(
            pv_kw_for_dev,
            bess_kwh_for_dev,
            matched_delivery_kw,
            strike_vnd_kwh,
            spec,
            sensitivities=finance_cfg.get("developer_sensitivities"),
        )

    sweep: list[dict[str, Any]] = []
    if not developer_block:
        strike_points = [strike_vnd_kwh * (0.6 + 0.8 * i / 20.0) for i in range(21)]
        sweep = run_strike_sweep_typed(inputs, strike_points)

    viable = [entry for entry in sweep if entry["buyer_savings_vs_evn_vnd"] > 0.0]
    recommended_strike = (
        max(entry["strike_vnd_kwh"] for entry in viable) if viable else None
    )

    # Build quality block with resource provenance (PHASE-03).
    solar_source = generation_source
    distance_km = provenance.get("distance_km")
    warnings: list[str] = []
    if reopt_summary is None:
        warnings.append(
            "Generic offsite result is directional: no bespoke orchestrator is registered for this case."
        )
    warnings.extend(generation_warnings)
    if distance_km is not None and distance_km >= 100.0:
        solar_source = "pvwatts_fallback_resource"
        warnings.append(
            f"solar resource {provenance.get('resource_file')} is {distance_km:.1f} km from site; using fallback resource"
        )

    quality: dict[str, Any] = {
        "basis": "reopt_and_pysam" if (reopt_summary is not None and developer_block) else "directional",
        "orchestrator": "generic_vn_dppa",
        "market_reference_price_type": market_type,
        "market_reference_proxy_fraction_of_evn": market.proxy_fraction_of_evn,
        "solar_profile_source": solar_source,
        "solar_resource_file": provenance.get("resource_file"),
        "solar_resource_latitude": provenance.get("resource_latitude"),
        "solar_resource_longitude": provenance.get("resource_longitude"),
        "solar_resource_distance_km": distance_km,
        "array_type": provenance.get("array_type"),
        "tilt_degrees": provenance.get("tilt_degrees"),
        "warnings": warnings,
    }

    decision: dict[str, Any] = {
        "buyer_savings_positive": savings > 0.0,
        "recommended_strike_vnd_kwh": recommended_strike,
    }
    if buyer_summary["break_even_strike_vnd"] is not None:
        decision["buyer_break_even_strike_vnd"] = buyer_summary["break_even_strike_vnd"]
    if developer_block:
        dev_needed = developer_block["developer_strike_needed_vnd"]["developer_and_lender"]
        decision["developer_strike_needed_vnd"] = dev_needed
        decision["viable_strike_overlap"] = (
            buyer_summary["break_even_strike_vnd"] is not None
            and float(buyer_summary["break_even_strike_vnd"]) >= float(dev_needed)
        )

    artifact: dict[str, Any] = {
        "case": deal_config.case,
        "model": _MODEL,
        "deal": {
            "case": deal_config.case,
            "regime_id": regime_id,
            "settlement_mechanism": contract_cfg.get("settlement_mechanism"),
            "contract_mode": mode,
            "strike_vnd_per_kwh": strike_vnd_kwh,
            "evn_average_vnd_per_kwh": weighted_evn,
            "exchange_rate_vnd_per_usd": fx,
        },
        "base_settlement": {
            "annual_summary": annual_summary,
            "hourly_ledger": settlement.hourly_ledger,
            "contract_params": asdict(settlement.contract_params),
            "market_source_label": settlement.market_source_label,
            "buyer_benchmark": benchmark,
            "buyer": buyer_summary,
            **({"buyer_sensitivities": buyer_sens} if buyer_sens else {}),
        },
        "strike_sweep": {"sweep": sweep, **({"developer_strike_needed_vnd": developer_block["developer_strike_needed_vnd"]} if developer_block else {})},
        "adder_sensitivity": {},
        "regime_stress": {},
        "decision": decision,
        "quality": quality,
    }
    if reopt_summary is not None:
        case_summary: dict[str, Any] = {
            **reopt_summary,
            "buyer": buyer_summary,
            "buyer_sensitivities": buyer_sens,
            **developer_block,
        }
        artifact["case_summary"] = case_summary
    elif developer_block:
        artifact["developer_finance"] = developer_block

    return artifact
