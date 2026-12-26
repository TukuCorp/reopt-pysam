# Saigon18 DPPA Case 3, corrected (draft)

26 Dec 2026. Draft to replace [the report of 21 Apr 2026](archive/2026-04/2026-04-21-dppa-case-3-final.html), whose numbers are wrong. Not final: the assumptions at the end need confirming.

**Within April's size limits, no strike works for both sides.** The buyer saves only below 1,700 VND/kWh. The developer needs at least 1,830 to earn its 8% real return, and 2,300 to meet a lender's usual debt cover of 1.3.

- **The cheapest plant** has no battery, and no strike works: the buyer's limit is 1,530 and the developer needs 1,620.
- **The cheapest plant with the workbook's sunnier profile** has no battery, and strikes from 1,300 to 1,510 work for both, but a lender needs 1,670. Add the workbook's site costs too and the developer needs 1,540, so no strike works.
- **At EVN's prices since 1 November 2026**, the buyer's limit drops to 1,200 to 1,280, and no strike works for any of these plants.

```mermaid
xychart-beta
    title "Contract strike within April's size limits, VND/kWh"
    x-axis ["Buyer saves below", "Case strike", "Developer NPV 0", "Lender target"]
    y-axis 0 --> 2500
    bar [1700, 1820, 1830, 2300]
```

This plant is 4,800 kWp of solar with a 1,500 kW / 1,650 kWh battery. It delivers 6.49 GWh a year, 3.5% of the factory's use.

| At a strike of 1,818 VND/kWh (5% below EVN) | Result | Pass? |
| --- | --- | --- |
| Buyer's yearly bill against EVN | 0.75 billion VND more (+0.2%) | No |
| Developer's net present value at 8% real | -$0.01M | No |
| Developer's return after tax and debt | 12.2% | — |
| Lowest yearly debt cover (needs 1.3) | 1.00 | No |

## Published and corrected

|  | Published, 21 Apr 2026 | Corrected | Why it changed |
| --- | --- | --- | --- |
| Strike, VND/kWh | 1,809.61 | 1,817.75 | Average weighted by the factory's use; peak hours read correctly |
| Price paid to the developer, VND/kWh | 2,334 | 1,818 | The grid charge goes to EVN, not to the developer |
| Energy delivered a year | 6.84GWh | 6.49 GWh | Counts what reaches the factory, including through the battery |
| Buyer pays more than EVN, a year | 2.9B VND/yr | 0.75 billion VND more | Settled hour by hour instead of on yearly averages |
| Developer NPV | -6,049,395 USD | -$0.01M | Battery energy is paid for; charges meant for a 100 MW plant removed; smaller battery, charged in full; panel wear added |
| Lowest debt cover | -0.175 | 1.00 | Same reasons |
| Strike the developer needs to cover its debt | 3,900+ VND/kWh | 1,810 VND/kWh | Same reasons |

The April solve also compared a tariff in VND with equipment in USD, so power looked about 25,000 times dearer than the plant and every size went to its upper limit. It left out the battery's cost per kWh. This solve uses one currency and charges the battery in full.

## Which plant is cheapest

The April case forced a battery and a minimum amount of solar. These runs drop the minimums and let the solver choose, up to the same upper limits.

| Case | Solar | Battery | Developer NPV | Buyer saves below | Developer needs | Lender needs |
| --- | --- | --- | --- | --- | --- | --- |
| Corrected, April's size limits | 4,800 kWp | 1,500 kW / 1,650 kWh | -$0.01M | 1,700 | 1,830 | 2,300 |
| No minimum size | 4,800 kWp | none | $0.37M | 1,530 | 1,620 | 2,080 |
| No minimum size, workbook's sunnier profile | 4,800 kWp | none | $1.22M | 1,510 | 1,300 | 1,670 |

Sizes are chosen to lower the cost of a factory that owns the plant itself, before any contract. Solar always goes to its upper limit, so a larger plant may be cheaper still. The battery stays at the smallest size allowed, and drops out when it may. Prices are in VND/kWh.

## What moves the answer

| Change | Developer NPV | Lowest debt cover | Developer needs, VND/kWh |
| --- | --- | --- | --- |
| As above | -$0.01M | 1.00 | 1,830 |
| No panel wear (April case) | $0.12M | 1.00 | 1,760 |
| Exchange rate 26,000 VND per USD (workbook) | -$0.08M | 0.98 | 1,860 |
| Battery replacement at 175 USD/kWh (April case) | -$0.04M | 1.00 | 1,840 |
| 150 USD/kWp of site and other costs (workbook) | -$0.57M | 0.85 | 2,130 |

| Change | Buyer's yearly bill against EVN | Buyer saves below, VND/kWh |
| --- | --- | --- |
| As above | 0.75 billion VND more | 1,700 |
| Contract volume cut for grid losses (workbook) | 0.72 billion VND more | 1,700 |
| Today's EVN prices and hours, strike 5% below them | 3.62 billion VND more | 1,280 |

The last row keeps the battery's timing from the old peak hours. Moving its output to the new evening peak (17:30 to 22:30) would help the buyer; that needs a new solve.

## Please confirm

1. **Battery cost.** $200/kWh with everything included, and $120/kWh set aside over years 7 to 10 to replace it. Both are from the project workbook.
2. **Site costs.** The workbook adds $150/kWp for the site and other items. The April case had none, so they appear only as a change above.
3. **Exchange rate.** 25,450 VND per USD, the contract basis. The workbook uses 26,000.
4. **Tariff.** The case uses the workbook's EVN prices with morning and evening peaks. EVN prices and peak hours changed on 1 Nov 2026.
5. **Sunshine.** The April solve makes 1,368 kWh per kWp a year. The workbook expects 1,708.
6. **Contract.** The buyer pays the market price (CFMP) plus losses and the grid charge of 523.34 VND/kWh, and tops the developer up from the market price (FMP) to the strike. The workbook also cuts the contract volume by about 4.6% for losses.
7. **Strike.** 5% below the factory's average EVN price. The workbook uses 1,800 VND/kWh.
8. **Ageing.** Panels lose 0.55% a year, as in the workbook. The workbook also has the battery lose 3% a year; here it keeps its full capacity until the money set aside replaces it.
9. **Growth and return.** Strike and running costs grow 4% a year, over 20 years, with 70% debt at 8.5% for 10 years. The target return is 8% above inflation of 4%. The workbook uses 10% before inflation, which gives an NPV of $0.37M.
10. **Tax.** 20% from the first year. The workbook includes a tax holiday, which would help the developer.

## How to repeat it

No web service or API key is needed.

```
python scripts/python/integration/build_saigon18_case_3_corrected_scenario.py
julia +lts --project=legacy/julia scripts/julia/solve_offline.jl scenarios/case_studies/saigon18/2026-12-26_saigon18_dppa-case-3_corrected.json artifacts/results/saigon18/2026-12-26_saigon18_dppa-case-3_corrected_results.json
python scripts/python/integration/analyze_saigon18_case_3_corrected.py
python scripts/python/integration/generate_saigon18_case_3_corrected_report.py
```

The analysis also reads the two runs without minimum sizes, which the first command writes to `scenarios/generated/saigon18/`. Solve them the same way. All results are in [2026-12-26-dppa-case-3-corrected.json](2026-12-26-dppa-case-3-corrected.json).
