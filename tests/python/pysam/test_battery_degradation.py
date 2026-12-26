"""The battery model must use the inputs it is given, and count income tax."""

from __future__ import annotations

from reopt_pysam_vn.pysam import pvwatts_battery


def _outputs(**changes) -> dict:
    inputs = pvwatts_battery.build_pvwatts_battery_single_owner_inputs(
        system_capacity_kw=1_000.0, battery_power_kw=500.0, battery_capacity_kwh=1_000.0,
        load_profile_kw=[800.0] * 8760, buy_rate_usd_per_kwh=[0.08] * 8760,
        sell_rate_usd_per_kwh=[0.0] * 8760, ppa_price_input_usd_per_kwh=0.05,
        solar_resource_file=str(pvwatts_battery.DEFAULT_SOLAR_RESOURCE_FILE),
    )
    for name, value in changes.items():
        setattr(inputs, name, value)
    return pvwatts_battery.run_pvwatts_battery_single_owner_model(inputs)["outputs"]


def test_faster_degradation_lowers_npv():
    npv = [_outputs(degradation_fraction_per_year=loss)["project_return_aftertax_npv_usd"] for loss in (0.005, 0.02)]
    assert npv[1] < npv[0]


def test_income_tax_lowers_the_equity_return():
    # Priced so the plant earns a taxable profit.
    plant = {"installed_cost_usd": 600_000.0, "ppa_price_input_usd_per_kwh": 0.12}
    untaxed, taxed = (_outputs(owner_tax_rate_fraction=rate, **plant)["equity_irr_fraction"] for rate in (0.0, 0.20))
    assert taxed < untaxed - 0.001
