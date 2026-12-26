"""Write the corrected Case 3 report. Every number in it comes from the analysis JSON.

python scripts/python/integration/generate_saigon18_case_3_corrected_report.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.python.integration.analyze_saigon18_case_3_corrected import OUT as DATA
from scripts.python.integration.analyze_saigon18_case_3_corrected import PUBLISHED_REPORT
from scripts.python.integration.build_saigon18_case_3_corrected_scenario import (
    BESS_REPLACEMENT_USD_PER_KWH,
    BESS_USD_PER_KWH,
    SCENARIO,
)

REPORT = DATA.with_suffix(".md")

# As printed in the published report.
PUBLISHED = {
    "strike": "1,809.61",
    "developer_price": "2,334",
    "buyer_extra": "2.9B VND/yr",
    "npv": "-6,049,395 USD",
    "dscr": "-0.175",
    "strike_needed": "3,900+ VND/kWh",
    "matched": "6.84GWh",
}


def vnd(value: float) -> str:
    return f"{value:,.0f}"


def rounded(value: float) -> str:
    """Strikes are solved to 5 VND, so print them to the nearest 10."""
    return f"{round(value, -1):,.0f}"


def billion(value: float) -> str:
    return f"{value / 1e9:.2f} billion VND"


def usd_m(value: float) -> str:
    return f"{'-' if value < 0 else ''}${abs(value) / 1e6:.2f}M"


def table(header: tuple[str, ...], rows: list[tuple[str, ...]]) -> str:
    lines = [header, tuple("---" for _ in header), *rows]
    return "\n".join("| " + " | ".join(row) + " |" for row in lines)


def dearer(extra: float) -> str:
    return f"{billion(abs(extra))} {'more' if extra > 0 else 'less'}"


def price_chart(rows: list[tuple[str, float]]) -> str:
    top = max(value for _, value in rows)
    axis = ", ".join(f'"{name}"' for name, _ in rows)
    bars = ", ".join(str(int(round(value, -1))) for _, value in rows)
    return (
        "```mermaid\nxychart-beta\n"
        "    title \"Contract strike within April's size limits, VND/kWh\"\n"
        f"    x-axis [{axis}]\n"
        f"    y-axis 0 --> {int(top // 500 + 1) * 500}\n"
        f"    bar [{bars}]\n```"
    )


TODAY = "today's EVN prices and hours, strike 5% below them"
SITE_COSTS = "150 USD/kWp of site and other costs (workbook)"


def limits(case: dict) -> tuple[float, float, float]:
    """The most the buyer can pay, then the least the developer and a lender need."""
    needed = case["developer_strike_needed_vnd"]
    return case["buyer"]["break_even_strike_vnd"], needed["positive_npv"], needed["lender_target"]


def headline(data: dict) -> str:
    cases = data["cases"]
    buyer, developer, lender = limits(cases["corrected"])
    lines = [
        f"**Within April's size limits, {'no strike works' if buyer < developer else 'some strikes work'} for both sides.** "
        f"The buyer saves only below {rounded(buyer)} VND/kWh. The developer needs at least {rounded(developer)} "
        f"to earn its 8% real return, and {rounded(lender)} to meet a lender's usual debt cover of {data['target_dscr']}."
    ]
    for name, label in (("no-minimum", "The cheapest plant"), ("workbook-solar", "The cheapest plant with the workbook's sunnier profile")):
        if "developer" not in cases[name]:
            continue
        buyer, developer, lender = limits(cases[name])
        battery = "a battery" if cases[name]["sizes"]["bess_kwh"] >= 1 else "no battery"
        outcome = (
            f"no strike works: the buyer's limit is {rounded(buyer)} and the developer needs {rounded(developer)}"
            if buyer < developer
            else f"strikes from {rounded(developer)} to {rounded(buyer)} work for both"
            + (f", but a lender needs {rounded(lender)}" if buyer < lender else ", and for a lender from " + rounded(lender))
        )
        if name == "workbook-solar" and buyer >= developer:
            with_costs = cases[name]["developer_sensitivities"][SITE_COSTS]["strike_needed_vnd"]
            outcome += (
                f". Add the workbook's site costs too and the developer needs {rounded(with_costs)}, "
                f"so {'no strike works' if buyer < with_costs else 'some strikes still work'}"
            )
        lines.append(f"- **{label}** has {battery}, and {outcome}.")
    built = [case for case in cases.values() if "developer" in case]
    today = [case["buyer_sensitivities"][TODAY]["break_even_strike_vnd"] for case in built]
    works = any(limit >= limits(case)[1] for limit, case in zip(today, built))
    lines.append(
        f"- **At EVN's prices since 1 November 2026**, the buyer's limit drops to {rounded(min(today))} to {rounded(max(today))}, "
        f"and {'some strikes still work' if works else 'no strike works for any of these plants'}."
    )
    return lines[0] + "\n\n" + "\n".join(lines[1:])


def render(data: dict) -> str:
    case = data["cases"]["corrected"]
    buyer, developer, needed = case["buyer"], case["developer"], case["developer_strike_needed_vnd"]
    strike = data["strike_vnd_per_kwh"]
    limit = buyer["break_even_strike_vnd"]
    sizes = case["sizes"]

    results = table(
        (f"At a strike of {vnd(strike)} VND/kWh (5% below EVN)", "Result", "Pass?"),
        [
            ("Buyer's yearly bill against EVN", dearer(buyer["extra_cost_vnd"]) + f" ({buyer['extra_cost_fraction']:+.1%})", "No" if buyer["extra_cost_vnd"] > 0 else "Yes"),
            ("Developer's net present value at 8% real", usd_m(developer["npv_usd"]), "Yes" if developer["npv_usd"] >= 0 else "No"),
            ("Developer's return after tax and debt", f"{developer['irr_fraction']:.1%}", "—"),
            (f"Lowest yearly debt cover (needs {data['target_dscr']})", f"{developer['min_dscr']:.2f}", "Yes" if developer["min_dscr"] >= data["target_dscr"] else "No"),
        ],
    )

    old_new = table(
        ("", "Published, 21 Apr 2026", "Corrected", "Why it changed"),
        [
            ("Strike, VND/kWh", PUBLISHED["strike"], f"{strike:,.2f}", "Average weighted by the factory's use; peak hours read correctly"),
            ("Price paid to the developer, VND/kWh", PUBLISHED["developer_price"], vnd(strike), "The grid charge goes to EVN, not to the developer"),
            ("Energy delivered a year", PUBLISHED["matched"], f"{case['delivered_kwh'] / 1e6:.2f} GWh", "Counts what reaches the factory, including through the battery"),
            ("Buyer pays more than EVN, a year", PUBLISHED["buyer_extra"], dearer(buyer["extra_cost_vnd"]), "Settled hour by hour instead of on yearly averages"),
            ("Developer NPV", PUBLISHED["npv"], usd_m(developer["npv_usd"]), "Battery energy is paid for; charges meant for a 100 MW plant removed; smaller battery, charged in full; panel wear added"),
            ("Lowest debt cover", PUBLISHED["dscr"], f"{developer['min_dscr']:.2f}", "Same reasons"),
            ("Strike the developer needs to cover its debt", PUBLISHED["strike_needed"], f"{rounded(needed['debt_paid'])} VND/kWh", "Same reasons"),
        ],
    )

    def plant(name: str) -> tuple[str, str]:
        size = data["cases"][name]["sizes"]
        battery = f"{vnd(size['bess_kw'])} kW / {vnd(size['bess_kwh'])} kWh" if size["bess_kwh"] >= 1 else "none"
        return f"{vnd(size['pv_kw'])} kWp", battery

    def plant_row(label: str, name: str) -> tuple[str, ...]:
        other = data["cases"][name]
        if "developer" not in other:
            return (label, "none", "none", "—", "—", "—", "—")
        return (label, *plant(name), usd_m(other["developer"]["npv_usd"]), *map(rounded, limits(other)))

    plants = table(
        ("Case", "Solar", "Battery", "Developer NPV", "Buyer saves below", "Developer needs", "Lender needs"),
        [
            plant_row("Corrected, April's size limits", "corrected"),
            plant_row("No minimum size", "no-minimum"),
            plant_row("No minimum size, workbook's sunnier profile", "workbook-solar"),
        ],
    )

    moves = table(
        ("Change", "Developer NPV", "Lowest debt cover", "Developer needs, VND/kWh"),
        [("As above", usd_m(developer["npv_usd"]), f"{developer['min_dscr']:.2f}", rounded(needed["positive_npv"]))]
        + [(name[0].upper() + name[1:], usd_m(v["npv_usd"]), f"{v['min_dscr']:.2f}", rounded(v["strike_needed_vnd"])) for name, v in case["developer_sensitivities"].items()],
    )
    buyer_moves = table(
        ("Change", "Buyer's yearly bill against EVN", "Buyer saves below, VND/kWh"),
        [("As above", dearer(buyer["extra_cost_vnd"]), rounded(limit))]
        + [(name[0].upper() + name[1:], dearer(v["extra_cost_vnd"]), rounded(v["break_even_strike_vnd"])) for name, v in case["buyer_sensitivities"].items()],
    )
    battery_note = (
        "The battery stays at the smallest size allowed, and drops out when it may."
        if sizes["bess_kwh"] < 1_651 and data["cases"]["no-minimum"]["sizes"]["bess_kwh"] < 1
        else ""
    )
    chart = price_chart(
        [
            ("Buyer saves below", limit),
            ("Case strike", strike),
            ("Developer NPV 0", needed["positive_npv"]),
            ("Lender target", needed["lender_target"]),
        ]
    )

    return f"""# Saigon18 DPPA Case 3, corrected (draft)

26 Dec 2026. Draft to replace [the report of 21 Apr 2026](archive/2026-04/{Path(PUBLISHED_REPORT).name}), whose numbers are wrong. Not final: the assumptions at the end need confirming.

{headline(data)}

{chart}

This plant is {vnd(sizes['pv_kw'])} kWp of solar with a {vnd(sizes['bess_kw'])} kW / {vnd(sizes['bess_kwh'])} kWh battery. It delivers {case['delivered_kwh'] / 1e6:.2f} GWh a year, {case['delivered_kwh'] / buyer['load_kwh']:.1%} of the factory's use.

{results}

## Published and corrected

{old_new}

The April solve also compared a tariff in VND with equipment in USD, so power looked about 25,000 times dearer than the plant and every size went to its upper limit. It left out the battery's cost per kWh. This solve uses one currency and charges the battery in full.

## Which plant is cheapest

The April case forced a battery and a minimum amount of solar. These runs drop the minimums and let the solver choose, up to the same upper limits.

{plants}

Sizes are chosen to lower the cost of a factory that owns the plant itself, before any contract. Solar always goes to its upper limit, so a larger plant may be cheaper still. {battery_note} Prices are in VND/kWh.

## What moves the answer

{moves}

{buyer_moves}

The last row keeps the battery's timing from the old peak hours. Moving its output to the new evening peak (17:30 to 22:30) would help the buyer; that needs a new solve.

## Please confirm

1. **Battery cost.** ${BESS_USD_PER_KWH:.0f}/kWh with everything included, and ${BESS_REPLACEMENT_USD_PER_KWH:.0f}/kWh set aside over years 7 to 10 to replace it. Both are from the project workbook.
2. **Site costs.** The workbook adds $150/kWp for the site and other items. The April case had none, so they appear only as a change above.
3. **Exchange rate.** {vnd(data['exchange_rate_vnd_per_usd'])} VND per USD, the contract basis. The workbook uses 26,000.
4. **Tariff.** The case uses the workbook's EVN prices with morning and evening peaks. EVN prices and peak hours changed on 1 Nov 2026.
5. **Sunshine.** The April solve makes {case['solar_made_kwh'] / sizes['pv_kw']:,.0f} kWh per kWp a year. The workbook expects {data['cases']['workbook-solar']['solar_made_kwh'] / data['cases']['workbook-solar']['sizes']['pv_kw']:,.0f}.
6. **Contract.** The buyer pays the market price (CFMP) plus losses and the grid charge of {data['grid_charge_vnd_per_kwh']} VND/kWh, and tops the developer up from the market price (FMP) to the strike. The workbook also cuts the contract volume by about 4.6% for losses.
7. **Strike.** 5% below the factory's average EVN price. The workbook uses 1,800 VND/kWh.
8. **Ageing.** Panels lose 0.55% a year, as in the workbook. The workbook also has the battery lose 3% a year; here it keeps its full capacity until the money set aside replaces it.
9. **Growth and return.** Strike and running costs grow 4% a year, over 20 years, with 70% debt at 8.5% for 10 years. The target return is 8% above inflation of 4%. The workbook uses 10% before inflation, which gives an NPV of {usd_m(developer['npv_at_10pct_usd'])}.
10. **Tax.** 20% from the first year. The workbook includes a tax holiday, which would help the developer.

## How to repeat it

No web service or API key is needed.

```
python scripts/python/integration/build_saigon18_case_3_corrected_scenario.py
julia +lts --project=legacy/julia scripts/julia/solve_offline.jl {SCENARIO.relative_to(SCENARIO.parents[3]).as_posix()} artifacts/results/saigon18/{SCENARIO.stem}_results.json
python scripts/python/integration/analyze_saigon18_case_3_corrected.py
python scripts/python/integration/generate_saigon18_case_3_corrected_report.py
```

The analysis also reads the two runs without minimum sizes, which the first command writes to `scenarios/generated/saigon18/`. Solve them the same way. All results are in [{DATA.name}]({DATA.name}).
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--out", type=Path, default=REPORT)
    args = parser.parse_args()
    args.out.write_text(render(json.loads(args.data.read_text(encoding="utf-8"))), encoding="utf-8", newline="\n")
    print(f"Written: {args.out}")


if __name__ == "__main__":
    main()
