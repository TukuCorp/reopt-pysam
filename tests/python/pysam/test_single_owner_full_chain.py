"""run_single_owner_model skips SAM's generation model. These runs include it and must agree exactly."""

import PySAM.CustomGeneration as cg
import PySAM.Grid as gr
import PySAM.Singleowner as so
import PySAM.Utilityrate5 as ur
import pytest
from reopt_pysam_vn.pysam import single_owner
from reopt_pysam_vn.pysam.metrics import extract_single_owner_outputs

PROFILE = [3000.0 * ((hour * 37) % 101) / 100 if 7 <= hour % 24 < 17 else 0.0 for hour in range(8760)]


def _full_chain(inputs):
    config = "CustomGenerationProfileSingleOwner"
    system = cg.default("CustomGenerationProfileNone")
    grid, utility, finance = (module.from_existing(system, config) for module in (gr, ur, so))
    system.Plant.system_capacity = inputs.system_capacity_kw
    system.Plant.derate = single_owner.GENERATION_DERATE_PERCENT
    system.Plant.energy_output_array = inputs.generation_profile_kw
    system.Plant.spec_mode = 1
    system.Lifetime.analysis_period = inputs.analysis_years
    system.Lifetime.system_use_lifetime_output = 0
    system.Lifetime.generic_degradation = [0.5]
    single_owner._configure_financial_model(finance, inputs)
    for model in (system, grid, utility, finance):
        model.execute()
    # Return values, not the model: the models share memory that dies with `system`.
    return extract_single_owner_outputs(finance), list(finance.Outputs.cf_total_revenue)[1:]


@pytest.mark.parametrize(
    "overrides",
    [
        {"ppa_price_input_usd_per_kwh": 0.0714},
        {"ppa_price_input_usd_per_kwh": 0.05, "analysis_years": 25, "zero_reference_plant_defaults": True},
    ],
)
def test_finance_run_equals_the_full_sam_chain(overrides):
    inputs = single_owner.build_single_owner_inputs(
        system_capacity_kw=4800.0,
        generation_profile_kw=PROFILE,
        annual_generation_kwh=sum(PROFILE),
        installed_cost_usd=2_000_000.0,
        **overrides,
    )
    result = single_owner.run_single_owner_model(inputs)
    outputs, revenue = _full_chain(inputs)
    assert result["outputs"] == outputs
    assert [row["total_revenue_usd"] for row in result["annual_cashflows"]] == revenue


def test_first_year_revenue_pays_for_all_the_energy():
    """SAM's derate is a percentage: a value of 1, meant as "no loss", sold 1% less energy."""
    inputs = single_owner.build_single_owner_inputs(
        system_capacity_kw=4800.0,
        generation_profile_kw=PROFILE,
        annual_generation_kwh=sum(PROFILE),
        ppa_price_input_usd_per_kwh=0.07,
    )
    revenue = single_owner.run_single_owner_model(inputs)["annual_cashflows"][0]["total_revenue_usd"]
    assert revenue == pytest.approx(sum(PROFILE) * 0.07, rel=1e-6)


def test_panel_wear_lowers_later_sales():
    inputs = single_owner.build_single_owner_inputs(
        system_capacity_kw=4800.0, ppa_escalation_rate_fraction=0.0, panel_wear_fraction_per_year=0.0055
    )
    years = [row["total_revenue_usd"] for row in single_owner.run_single_owner_model(inputs)["annual_cashflows"]]
    assert years[1] / years[0] == pytest.approx(1 - 0.0055, rel=1e-6)
    assert years[19] / years[0] == pytest.approx((1 - 0.0055) ** 19, rel=1e-6)


def test_panel_wear_can_be_the_total_lost_by_each_year():
    lost = (0.0, 0.02) + (0.10,) * 18
    inputs = single_owner.build_single_owner_inputs(
        system_capacity_kw=4800.0, ppa_escalation_rate_fraction=0.0, panel_wear_fraction_per_year=lost
    )
    years = [row["total_revenue_usd"] for row in single_owner.run_single_owner_model(inputs)["annual_cashflows"]]
    assert [year / years[0] for year in years] == pytest.approx([1 - share for share in lost], rel=1e-6)
