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
    # A kink, like the one income tax puts in the developer's NPV.
    for margin in (lambda s: s - 2_345.6, lambda s: (s - 2_345.6) * (1.0 if s < 2_345.6 else 0.2)):
        assert 2_345.6 <= find_strike(margin) <= 2_346.6
    with pytest.raises(ValueError, match="fails even at"):
        find_strike(lambda strike: -1.0)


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

    def with_buyer_limit(limit: float, today: float) -> tuple[str, str]:
        changed = json.loads(json.dumps(report_data))
        for case in changed["cases"].values():
            case["buyer"]["break_even_strike_vnd"] = 0.0
            case["buyer_sensitivities"][report.TODAY]["break_even_strike_vnd"] = 0.0
        case = changed["cases"]["corrected"]
        case["buyer"]["break_even_strike_vnd"] = limit
        case["buyer_sensitivities"][report.TODAY]["break_even_strike_vnd"] = today
        return report.verdict(case), report.headline(changed)

    _, base, workbook = report.limits(report_data["cases"]["corrected"])
    assert base < workbook
    assert with_buyer_limit(base - 1, 0.0)[0] == "No"
    assert "No plant has a strike" in with_buyer_limit(base - 1, 0.0)[1]
    assert with_buyer_limit(base + 1, 0.0)[0] == "Only in the base case"
    verdict, lead = with_buyer_limit(workbook + 1, 0.0)
    assert verdict == "Yes" and "only for \"April's size limits\"" in lead and "no plant works on either basis" in lead
    assert "only \"April's size limits\" can still work" in with_buyer_limit(0.0, base + 1)[1]


def test_debt_is_cut_until_the_lender_test_passes(monkeypatch):
    analyze = _script("analyze_saigon18_case_3_corrected")
    sun = [3_000.0 if 8 <= hour % 24 < 16 else 0.0 for hour in range(8760)]
    full = analyze.screen_developer(4_800.0, 1_650.0, sun, 1_300.0)
    assert full["min_dscr"] < analyze.TARGET_DSCR
    runs = []
    screen = analyze.screen_developer
    monkeypatch.setattr(analyze, "screen_developer", lambda *args, **changes: runs.append(screen(*args, **changes)) or runs[-1])
    npv = analyze.npv_with_safe_debt(4_800.0, 1_650.0, sun, 1_300.0)
    assert runs[-1]["min_dscr"] == pytest.approx(analyze.TARGET_DSCR, abs=1e-3)
    assert npv == runs[-1]["npv_usd"] < full["npv_usd"]


def test_each_workbook_change_moves_the_developer_the_right_way():
    analyze = _script("analyze_saigon18_case_3_corrected")
    sun = [3_000.0 if 8 <= hour % 24 < 16 else 0.0 for hour in range(8760)]
    base = analyze.screen_developer(4_800.0, 0.0, sun, 1_600.0)["npv_usd"]
    moves = {name: analyze.screen_developer(4_800.0, 0.0, sun, 1_600.0, **extra)["npv_usd"] - base for name, extra in analyze.WORKBOOK_EXTRAS.items()}
    assert min(abs(move) for move in moves.values()) > 1_000.0, moves
    assert sum(len(extra) for extra in analyze.WORKBOOK_EXTRAS.values()) == len(analyze.WORKBOOK_BASIS) == 11
    assert {name for name, move in moves.items() if move > 0} == {
        "strike grows 5% a year, not 4%",
        "tax holiday, then lower rates to year 15",
        "return target 10% a year, not 8% above inflation",
    }


def test_panel_wear_is_counted_once(report_data, scenario):
    """REopt averages yearly wear into its output, and the finance step applies wear itself, so it needs first-year output."""
    first_year = sum(scenario["PV"]["production_factor_series"]) * scenario["PV"]["max_kw"]
    assert report_data["cases"]["corrected"]["solar_made_kwh"] == pytest.approx(first_year, rel=1e-3)
    # Without a battery the factory uses nearly all of it at once.
    assert report_data["cases"]["no-minimum"]["delivered_kwh"] == pytest.approx(first_year, rel=2e-3)


def test_every_plant_stays_inside_the_april_limits(report_data, scenario):
    assert report_data["cases"]["corrected"]["sizes"]["bess_kwh"] == scenario["ElectricStorage"]["min_kwh"]
    assert {case["sizes"]["pv_kw"] for case in report_data["cases"].values()} == {scenario["PV"]["max_kw"]}


def test_the_strikes_needed_use_the_lender_test_and_the_whole_workbook(extracted, monkeypatch):
    from reopt_pysam_vn.analysis import developer_finance

    analyze = _script("analyze_saigon18_case_3_corrected")
    asked = []
    monkeypatch.setattr(
        developer_finance,
        "npv_with_safe_debt",
        lambda pv, bess, sun, strike, spec, **changes: asked.append(changes) or len(asked),
    )
    monkeypatch.setattr(developer_finance, "find_strike", lambda margin, **_kw: margin(1_800.0))
    solar = [0.0 if hour % 24 < 6 or hour % 24 > 17 else 2_000.0 for hour in range(8760)]
    solved = {
        "PV": {
            "size_kw": 4_800.0,
            "year_one_energy_produced_kwh": 1.04 * sum(solar),
            "annual_energy_produced_kwh": sum(solar),
            "electric_to_load_series_kw": solar,
        },
        "Financial": {"npv": 0.0},
    }
    case = analyze.analyze_case(solved, extracted, 1_800.0)
    load = analyze.load_saigon18_load_series(extracted)
    assert case["delivered_kwh"] == pytest.approx(sum(min(1.04 * kw, used) for kw, used in zip(solar, load)))
    whole = case["developer_sensitivities"][analyze.ALL_WORKBOOK]["strike_needed_vnd"]
    assert asked[whole - 1] == analyze.WORKBOOK_BASIS
    assert asked[case["developer_strike_needed_vnd"]["developer_and_lender"] - 1] == {}
