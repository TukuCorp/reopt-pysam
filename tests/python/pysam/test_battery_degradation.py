"""The battery model must use the degradation it is given."""

from __future__ import annotations

from reopt_pysam_vn.pysam import pvwatts_battery


def test_faster_degradation_lowers_npv():
    npv = []
    for degradation in (0.005, 0.02):
        inputs = pvwatts_battery.build_pvwatts_battery_single_owner_inputs(
            system_capacity_kw=1_000.0, battery_power_kw=500.0, battery_capacity_kwh=1_000.0,
            load_profile_kw=[800.0] * 8760, buy_rate_usd_per_kwh=[0.08] * 8760,
            sell_rate_usd_per_kwh=[0.0] * 8760, ppa_price_input_usd_per_kwh=0.05,
            solar_resource_file=str(pvwatts_battery.DEFAULT_SOLAR_RESOURCE_FILE),
        )
        inputs.degradation_fraction_per_year = degradation
        result = pvwatts_battery.run_pvwatts_battery_single_owner_model(inputs)
        npv.append(result["outputs"]["project_return_aftertax_npv_usd"])

    assert npv[1] < npv[0]
