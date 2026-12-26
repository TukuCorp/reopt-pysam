"""Write the corrected Case 3 report. Every number in it comes from the analysis JSON.

python scripts/python/integration/generate_saigon18_case_3_corrected_report.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.python.integration.analyze_saigon18_case_3_corrected import ALL_WORKBOOK, PUBLISHED_REPORT
from scripts.python.integration.analyze_saigon18_case_3_corrected import OUT as DATA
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


TAX = "tax holiday, then lower rates to year 15 (workbook)"
TODAY = "today's EVN prices and hours, strike 5% below them"
PLANTS = {
    "corrected": "April's size limits",
    "no-minimum": "Cheapest plant",
    "workbook-solar": "Cheapest plant, workbook's sunnier profile",
}


def built(data: dict) -> dict[str, dict]:
    """The cases in which the solver built a plant."""
    return {name: data["cases"][name] for name in PLANTS if "developer" in data["cases"][name]}


def limits(case: dict) -> tuple[float, float, float, float]:
    """The most the buyer can pay; the least the developer needs, then with the workbook's costs; the least a lender needs."""
    needed = case["developer_strike_needed_vnd"]
    everything = case["developer_sensitivities"][ALL_WORKBOOK]["strike_needed_vnd"]
    return case["buyer"]["break_even_strike_vnd"], needed["positive_npv"], everything, needed["lender_target"]


def verdict(case: dict) -> str:
    buyer, simple, everything, _ = limits(case)
    if buyer >= max(simple, everything):
        return "Yes"
    return "Only on April's simpler costs" if buyer >= simple else "No"


def plant_name(name: str) -> str:
    return PLANTS[name][0].lower() + PLANTS[name][1:] if name != "corrected" else PLANTS[name]


def headline(data: dict) -> str:
    cases = built(data)
    everywhere = [name for name, case in cases.items() if verdict(case) == "Yes"]
    simple = [name for name, case in cases.items() if verdict(case) != "No"]

    def listed(names: list[str]) -> str:
        return " and ".join(f'"{plant_name(name)}"' for name in names)

    lead = (
        f"**With all the project workbook's costs, a strike suits both sides only for {listed(everywhere)}.**"
        if everywhere
        else "**With all the project workbook's costs, no strike suits both the buyer and the developer.**"
    )
    lead += f" On April's simpler costs, one does for {listed(simple)}." if simple else " On April's simpler costs, none does either."
    rows = []
    for name, case in cases.items():
        buyer, simple_need, everything, lender = limits(case)
        rows.append((PLANTS[name], rounded(buyer), rounded(simple_need), rounded(everything), rounded(lender), verdict(case)))
    today = {name: case["buyer_sensitivities"][TODAY]["break_even_strike_vnd"] for name, case in cases.items()}
    still = [name for name, limit in today.items() if limit >= limits(cases[name])[1]]
    close = min(limits(cases[name])[1] - limit for name, limit in today.items())
    now = (
        f"On EVN's prices since 1 November 2026 the buyer's limit drops to {rounded(min(today.values()))} to {rounded(max(today.values()))}, and "
        + (f"only {listed(still)} still works." if still else f"no plant works on either set of costs. The closest misses by about {rounded(close)} VND/kWh.")
    )
    return "\n\n".join([
        lead,
        table(("Strike, VND/kWh", "Buyer saves below", "Developer needs, April's costs", "Developer needs, all workbook costs", f"Lender needs (debt cover {data['target_dscr']}), April's costs", "Can both agree?"), rows),
        now,
    ])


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
            ("Energy delivered, first year", PUBLISHED["matched"], f"{case['delivered_kwh'] / 1e6:.2f} GWh", "Counts what reaches the factory, including through the battery"),
            ("Buyer pays more than EVN, a year", PUBLISHED["buyer_extra"], dearer(buyer["extra_cost_vnd"]), "Settled hour by hour instead of on yearly averages"),
            ("Developer NPV", PUBLISHED["npv"], usd_m(developer["npv_usd"]), "Battery energy is paid for; charges meant for a 100 MW plant removed; smaller battery, charged in full; panel wear added"),
            ("Lowest debt cover", PUBLISHED["dscr"], f"{developer['min_dscr']:.2f}", "Same reasons"),
            ("Strike the developer needs to cover its debt", PUBLISHED["strike_needed"], f"{rounded(needed['debt_paid'])} VND/kWh", "Same reasons"),
        ],
    )

    def plant_row(name: str) -> tuple[str, ...]:
        other = data["cases"][name]
        size = other["sizes"]
        if "developer" not in other:
            return (PLANTS[name], "none", "none", "—", "—")
        battery = f"{vnd(size['bess_kw'])} kW / {vnd(size['bess_kwh'])} kWh" if size["bess_kwh"] >= 1 else "none"
        return (PLANTS[name], f"{vnd(size['pv_kw'])} kWp", battery, usd_m(other["developer"]["capex_usd"]), usd_m(other["developer"]["npv_usd"]))

    plants = table(("", "Solar", "Battery", "Cost to build", "Developer NPV at the case strike"), [plant_row(name) for name in PLANTS])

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
            ("Developer needs", needed["positive_npv"]),
            ("Same, workbook costs", case["developer_sensitivities"][ALL_WORKBOOK]["strike_needed_vnd"]),
            ("Lender needs", needed["lender_target"]),
        ]
    )

    return f"""# Saigon18 DPPA Case 3, corrected (draft)

26 Dec 2026. Draft to replace [the report of 21 Apr 2026](archive/2026-04/{Path(PUBLISHED_REPORT).name}), whose numbers are wrong. Not final: the assumptions at the end need confirming.

{headline(data)}

## April's size limits in detail

{chart}

The plant is {vnd(sizes['pv_kw'])} kWp of solar with a {vnd(sizes['bess_kw'])} kW / {vnd(sizes['bess_kwh'])} kWh battery. It delivers {case['delivered_kwh'] / 1e6:.2f} GWh in its first year, {case['delivered_kwh'] / buyer['load_kwh']:.1%} of the factory's use.

{results}

## Published and corrected

{old_new}

The April solve also compared a tariff in VND with equipment in USD, so power looked about 25,000 times dearer than the plant and every size went to its upper limit. It left out the battery's cost per kWh. This solve uses one currency and charges the battery in full.

## The three plants

The April case forced a battery and a minimum amount of solar. The two cheapest-plant runs drop the minimums and let the solver choose, up to the same upper limits.

{plants}

Sizes are chosen to lower the cost of a factory that owns the plant itself, before any contract. Solar always goes to its upper limit, so a larger plant may be cheaper still. {battery_note}

## What moves the answer, within April's size limits

{moves}

{buyer_moves}

The last row keeps the battery's timing from the old peak hours. Moving its output to the new evening peak (17:30 to 22:30) would help the buyer; that needs a new solve.

## Please confirm

1. **Battery cost.** ${BESS_USD_PER_KWH:.0f}/kWh with everything included, and ${BESS_REPLACEMENT_USD_PER_KWH:.0f}/kWh set aside over years 7 to 10 to replace it. Both are from the project workbook.
2. **Costs April left out.** The workbook adds $150/kWp for the site and other items, $4/kWp a year for asset management and other running costs, and 1% downtime. They count only in the "all workbook costs" figures.
3. **Exchange rate.** {vnd(data['exchange_rate_vnd_per_usd'])} VND per USD, the contract basis. The workbook uses 26,000.
4. **Tariff.** The case uses the workbook's EVN prices with morning and evening peaks. EVN prices and peak hours changed on 1 Nov 2026.
5. **Sunshine.** The April profile makes {case['solar_made_kwh'] / sizes['pv_kw']:,.0f} kWh per kWp in the first year. The workbook expects {data['cases']['workbook-solar']['solar_made_kwh'] / data['cases']['workbook-solar']['sizes']['pv_kw']:,.0f}.
6. **Contract.** The buyer pays the market price (CFMP) plus losses and the grid charge of {data['grid_charge_vnd_per_kwh']} VND/kWh, and tops the developer up from the market price (FMP) to the strike. The workbook also cuts the contract volume by about 4.6% for losses.
7. **Strike.** 5% below the factory's average EVN price. The workbook uses 1,800 VND/kWh.
8. **Ageing.** Panels lose 0.55% a year, as in the workbook. The workbook also has the battery lose 3% a year; here it keeps its full capacity until the money set aside replaces it.
9. **Growth and return.** Strike and running costs grow 4% a year, over 20 years, with 70% debt at 8.5% for 10 years. The target return is 8% above inflation of 4%. The workbook uses 10% before inflation, which gives an NPV of {usd_m(developer['npv_at_10pct_usd'])}.
10. **Tax.** 20% from the first year, with depreciation over 15 years. The workbook has no tax for 4 years, 5% for 9, 10% for 2 and then 20%, with depreciation over 20 years. Alone, its tax rates lower the strike the developer needs by {vnd(needed['positive_npv'] - case['developer_sensitivities'][TAX]['strike_needed_vnd'])} VND/kWh.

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
