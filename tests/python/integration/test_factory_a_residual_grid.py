"""Factory A's remaining grid bill must use the hours solar and battery really served."""

from __future__ import annotations

import pytest

from scripts.python.integration import run_factory_a_pysam


def test_residual_grid_is_hourly_and_includes_battery_charging():
    grid = run_factory_a_pysam.residual_grid_kw([10.0, 10.0], [8.0, 0.0], [0.0, 3.0])

    assert grid == [2.0, 13.0]


def test_model_can_return_hourly_served_load():
    from reopt_pysam_vn.pysam import pvwatts_battery

    inputs = pvwatts_battery.build_pvwatts_battery_single_owner_inputs(
        system_capacity_kw=1_000.0, battery_power_kw=500.0, battery_capacity_kwh=1_000.0,
        load_profile_kw=[800.0] * 8760, buy_rate_usd_per_kwh=[0.08] * 8760,
        sell_rate_usd_per_kwh=[0.0] * 8760, ppa_price_input_usd_per_kwh=0.05,
        solar_resource_file=str(pvwatts_battery.DEFAULT_SOLAR_RESOURCE_FILE),
    )
    inputs.include_hourly_served_load = True

    result = pvwatts_battery.run_pvwatts_battery_single_owner_model(inputs)

    served = result.pop("hourly_served_load_kw")
    assert len(served) == len(result.pop("hourly_grid_to_battery_kw")) == 8760
    assert min(served[:5]) < max(served)
    assert sum(served) == pytest.approx(result["energy_summary"]["annual_matched_load_kwh"], rel=0.01)
