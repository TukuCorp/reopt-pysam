"""The corrected Case 3: one currency, the battery's full cost, and a report that matches its data."""

from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest
from reopt_pysam_vn.integration.dppa_case_3 import load_saigon18_tou_series

REPO_ROOT = Path(__file__).resolve().parents[3]
CASE_DIR = REPO_ROOT / "scenarios" / "case_studies" / "saigon18"
FX = 25_450.0


def _script(name: str):
    return importlib.import_module(f"scripts.python.integration.{name}")


@pytest.fixture(scope="module")
def extracted() -> dict:
    path = REPO_ROOT / "data" / "interim" / "saigon18" / "2026-03-20_saigon18_extracted_inputs.json"
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def scenario() -> dict:
    return json.loads((CASE_DIR / "2026-12-26_saigon18_dppa-case-3_corrected.json").read_text(encoding="utf-8"))


def test_the_tariff_is_in_dollars_like_the_equipment(scenario, extracted):
    rates = scenario["ElectricTariff"]["tou_energy_rates_per_kwh"]
    assert rates == pytest.approx([vnd / FX for vnd in load_saigon18_tou_series(extracted)], abs=1e-8)
    assert 0.03 < min(rates) < max(rates) < 0.20


def test_the_battery_is_charged_in_full(scenario):
    battery = scenario["ElectricStorage"]
    assert battery["installed_cost_per_kwh"] == 200.0
    assert battery["replace_cost_per_kwh"] == 120.0
    # REopt adds a fixed 222,115 USD to every battery unless told not to.
    assert battery["installed_cost_constant"] == 0


def test_only_money_and_solar_inputs_changed_since_april(scenario):
    april = json.loads((CASE_DIR / "2026-04-21_saigon18_dppa-case-3_bounded-opt_tou.json").read_text(encoding="utf-8"))
    assert scenario["ElectricLoad"] == april["ElectricLoad"]
    assert scenario["Site"] == april["Site"]
    for part, limits in (("PV", ("min_kw", "max_kw")), ("ElectricStorage", ("min_kw", "max_kw", "min_kwh", "max_kwh"))):
        assert {k: scenario[part][k] for k in limits} == {k: april[part][k] for k in limits}


def test_the_tracked_scenario_is_what_the_builder_makes(scenario, extracted):
    builder = _script("build_saigon18_case_3_corrected_scenario")
    april = json.loads(builder.APRIL_SCENARIO.read_text(encoding="utf-8"))
    assert builder.build_scenario(april, extracted, scenario["PV"]["production_factor_series"]) == scenario


def test_the_buyer_breaks_even_at_the_break_even_strike(extracted):
    analyze = _script("analyze_saigon18_case_3_corrected")
    delivered = [1_000.0 if 8 <= h % 24 < 16 else 0.0 for h in range(8760)]
    break_even = analyze.settle_buyer(delivered, extracted, 1_800.0)["break_even_strike_vnd"]
    assert analyze.settle_buyer(delivered, extracted, break_even)["extra_cost_vnd"] == pytest.approx(0.0, abs=1.0)


def test_the_strike_search_returns_the_lowest_that_passes():
    find_strike = _script("analyze_saigon18_case_3_corrected").find_strike
    assert find_strike(lambda strike: strike >= 2_345.6) == pytest.approx(2_345.6, abs=5.0)
    with pytest.raises(ValueError, match="fails even at"):
        find_strike(lambda strike: False)


@pytest.fixture(scope="module")
def report_data() -> dict:
    return json.loads((REPO_ROOT / "reports" / "2026-12-26-dppa-case-3-corrected.json").read_text(encoding="utf-8"))


def test_the_tracked_report_is_what_its_data_says(report_data):
    report = _script("generate_saigon18_case_3_corrected_report")
    assert report.REPORT.read_text(encoding="utf-8") == report.render(report_data)


def test_old_values_are_quoted_from_the_published_report(report_data):
    report = _script("generate_saigon18_case_3_corrected_report")
    published = (REPO_ROOT / report_data["published_report"]).read_text(encoding="utf-8")
    missing = [value for value in report.PUBLISHED.values() if value not in published]
    assert not missing


def test_the_headline_follows_the_numbers(report_data):
    report = _script("generate_saigon18_case_3_corrected_report")

    def with_buyer_limit(name: str, limit: float, today: float) -> str:
        changed = json.loads(json.dumps(report_data))
        case = changed["cases"][name]
        case["buyer"]["break_even_strike_vnd"] = limit
        case["buyer_sensitivities"][report.TODAY]["break_even_strike_vnd"] = today
        return report.headline(changed)

    case = report_data["cases"]["corrected"]
    _, simple, everything, _ = report.limits(case)
    assert "only for \"April's size limits\"" in with_buyer_limit("corrected", everything + 1, 0.0)
    assert "one does for \"April's size limits\"" in with_buyer_limit("corrected", simple + 1, 0.0)
    assert "only \"April's size limits\" still works" in with_buyer_limit("corrected", 0.0, simple + 1)
    for name, plant in report_data["cases"].items():
        buyer, simple, everything, _ = report.limits(plant)
        expected = "Yes" if buyer >= max(simple, everything) else "Only on April's simpler costs" if buyer >= simple else "No"
        assert report.verdict(plant) == expected, name


def test_panel_wear_is_counted_once(report_data, scenario):
    """REopt averages yearly wear into its output, and the finance step applies wear itself, so it needs first-year output."""
    first_year = sum(scenario["PV"]["production_factor_series"]) * scenario["PV"]["max_kw"]
    assert report_data["cases"]["corrected"]["solar_made_kwh"] == pytest.approx(first_year, rel=1e-3)
    # Without a battery the factory uses nearly all of it at once.
    assert report_data["cases"]["no-minimum"]["delivered_kwh"] == pytest.approx(first_year, rel=2e-3)


def test_every_plant_stays_inside_the_april_limits(report_data, scenario):
    assert report_data["cases"]["corrected"]["sizes"]["bess_kwh"] == scenario["ElectricStorage"]["min_kwh"]
    assert {case["sizes"]["pv_kw"] for case in report_data["cases"].values()} == {scenario["PV"]["max_kw"]}
