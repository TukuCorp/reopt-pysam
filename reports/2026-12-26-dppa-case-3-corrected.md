# Saigon18 DPPA Case 3, corrected (draft)

26 Dec 2026. Draft to replace [the report of 21 Apr 2026](archive/2026-04/2026-04-21-dppa-case-3-final.html), whose numbers are wrong. Not final: the assumptions at the end need confirming.

**With all the project workbook's costs, no strike suits both the buyer and the developer.** On April's simpler costs, one does for "cheapest plant, workbook's sunnier profile".

| Strike, VND/kWh | Buyer saves below | Developer needs, April's costs | Developer needs, all workbook costs | Lender needs (debt cover 1.3), April's costs | Can both agree? |
| --- | --- | --- | --- | --- | --- |
| April's size limits | 1,700 | 1,750 | 2,130 | 2,220 | No |
| Cheapest plant | 1,530 | 1,560 | 1,930 | 2,000 | No |
| Cheapest plant, workbook's sunnier profile | 1,510 | 1,250 | 1,540 | 1,610 | Only on April's simpler costs |

On EVN's prices since 1 November 2026 the buyer's limit drops to 1,200 to 1,280, and no plant works on either set of costs. The closest misses by about 50 VND/kWh.

## April's size limits in detail

```mermaid
xychart-beta
    title "Contract strike within April's size limits, VND/kWh"
    x-axis ["Buyer saves below", "Case strike", "Developer needs", "Same, workbook costs", "Lender needs"]
    y-axis 0 --> 2500
    bar [1700, 1820, 1750, 2130, 2220]
```

The plant is 4,800 kWp of solar with a 1,500 kW / 1,650 kWh battery. It delivers 6.76 GWh in its first year, 3.7% of the factory's use.

| At a strike of 1,818 VND/kWh (5% below EVN) | Result | Pass? |
| --- | --- | --- |
| Buyer's yearly bill against EVN | 0.78 billion VND more (+0.2%) | No |
| Developer's net present value at 8% real | $0.13M | Yes |
| Developer's return after tax and debt | 13.2% | — |
| Lowest yearly debt cover (needs 1.3) | 1.05 | No |

## Published and corrected

|  | Published, 21 Apr 2026 | Corrected | Why it changed |
| --- | --- | --- | --- |
| Strike, VND/kWh | 1,809.61 | 1,817.75 | Average weighted by the factory's use; peak hours read correctly |
| Price paid to the developer, VND/kWh | 2,334 | 1,818 | The grid charge goes to EVN, not to the developer |
| Energy delivered, first year | 6.84GWh | 6.76 GWh | Counts what reaches the factory, including through the battery |
| Buyer pays more than EVN, a year | 2.9B VND/yr | 0.78 billion VND more | Settled hour by hour instead of on yearly averages |
| Developer NPV | -6,049,395 USD | $0.13M | Battery energy is paid for; charges meant for a 100 MW plant removed; smaller battery, charged in full; panel wear added |
| Lowest debt cover | -0.175 | 1.05 | Same reasons |
| Strike the developer needs to cover its debt | 3,900+ VND/kWh | 1,740 VND/kWh | Same reasons |

The April solve also compared a tariff in VND with equipment in USD, so power looked about 25,000 times dearer than the plant and every size went to its upper limit. It left out the battery's cost per kWh. This solve uses one currency and charges the battery in full.

## The three plants

The April case forced a battery and a minimum amount of solar. The two cheapest-plant runs drop the minimums and let the solver choose, up to the same upper limits.

|  | Solar | Battery | Cost to build | Developer NPV at the case strike |
| --- | --- | --- | --- | --- |
| April's size limits | 4,800 kWp | 1,500 kW / 1,650 kWh | $3.93M | $0.13M |
| Cheapest plant | 4,800 kWp | none | $3.60M | $0.52M |
| Cheapest plant, workbook's sunnier profile | 4,800 kWp | none | $3.60M | $1.40M |

Sizes are chosen to lower the cost of a factory that owns the plant itself, before any contract. Solar always goes to its upper limit, so a larger plant may be cheaper still. The battery stays at the smallest size allowed, and drops out when it may.

## What moves the answer, within April's size limits

| Change | Developer NPV | Lowest debt cover | Developer needs, VND/kWh |
| --- | --- | --- | --- |
| As above | $0.13M | 1.05 | 1,750 |
| No panel wear (April case) | $0.27M | 1.05 | 1,690 |
| Battery replacement at 175 USD/kWh (April case) | $0.10M | 1.05 | 1,770 |
| 150 USD/kWp of site and other costs (workbook) | -$0.43M | 0.88 | 2,040 |
| 4 USD/kWp a year of other running costs, 99% availability (workbook) | -$0.05M | 0.99 | 1,840 |
| Tax holiday, then lower rates to year 15 (workbook) | $0.26M | 1.05 | 1,710 |
| Depreciation over 20 years, not 15 (workbook) | $0.09M | 1.05 | 1,780 |
| Exchange rate 26,000 VND per USD (workbook) | $0.06M | 1.03 | 1,790 |
| All five workbook items together | -$0.68M | 0.82 | 2,130 |

| Change | Buyer's yearly bill against EVN | Buyer saves below, VND/kWh |
| --- | --- | --- |
| As above | 0.78 billion VND more | 1,700 |
| Contract volume cut for grid losses (workbook) | 0.75 billion VND more | 1,700 |
| Today's EVN prices and hours, strike 5% below them | 3.78 billion VND more | 1,280 |

The last row keeps the battery's timing from the old peak hours. Moving its output to the new evening peak (17:30 to 22:30) would help the buyer; that needs a new solve.

## Please confirm

1. **Battery cost.** $200/kWh with everything included, and $120/kWh set aside over years 7 to 10 to replace it. Both are from the project workbook.
2. **Costs April left out.** The workbook adds $150/kWp for the site and other items, $4/kWp a year for asset management and other running costs, and 1% downtime. They count only in the "all workbook costs" figures.
3. **Exchange rate.** 25,450 VND per USD, the contract basis. The workbook uses 26,000.
4. **Tariff.** The case uses the workbook's EVN prices with morning and evening peaks. EVN prices and peak hours changed on 1 Nov 2026.
5. **Sunshine.** The April profile makes 1,426 kWh per kWp in the first year. The workbook expects 1,779.
6. **Contract.** The buyer pays the market price (CFMP) plus losses and the grid charge of 523.34 VND/kWh, and tops the developer up from the market price (FMP) to the strike. The workbook also cuts the contract volume by about 4.6% for losses.
7. **Strike.** 5% below the factory's average EVN price. The workbook uses 1,800 VND/kWh.
8. **Ageing.** Panels lose 0.55% a year, as in the workbook. The workbook also has the battery lose 3% a year; here it keeps its full capacity until the money set aside replaces it.
9. **Growth and return.** Strike and running costs grow 4% a year, over 20 years, with 70% debt at 8.5% for 10 years. The target return is 8% above inflation of 4%. The workbook uses 10% before inflation, which gives an NPV of $0.54M.
10. **Tax.** 20% from the first year, with depreciation over 15 years. The workbook has no tax for 4 years, 5% for 9, 10% for 2 and then 20%, with depreciation over 20 years. Alone, its tax rates lower the strike the developer needs by 44 VND/kWh.

## How to repeat it

No web service or API key is needed.

```
python scripts/python/integration/build_saigon18_case_3_corrected_scenario.py
julia +lts --project=legacy/julia scripts/julia/solve_offline.jl scenarios/case_studies/saigon18/2026-12-26_saigon18_dppa-case-3_corrected.json artifacts/results/saigon18/2026-12-26_saigon18_dppa-case-3_corrected_results.json
python scripts/python/integration/analyze_saigon18_case_3_corrected.py
python scripts/python/integration/generate_saigon18_case_3_corrected_report.py
```

The analysis also reads the two runs without minimum sizes, which the first command writes to `scenarios/generated/saigon18/`. Solve them the same way. All results are in [2026-12-26-dppa-case-3-corrected.json](2026-12-26-dppa-case-3-corrected.json).
