# Saigon18 DPPA Case 3, corrected (draft)

26 Dec 2026. Draft to replace [the report of 21 Apr 2026](archive/2026-04/2026-04-21-dppa-case-3-final.html), whose numbers are wrong. Not final: the assumptions at the end need confirming.

**A strike can suit the buyer, developer and lender only for "cheapest plant, workbook's sunnier profile".** On the workbook's own basis the room is 1,480 to 1,510 VND/kWh.

| Strike, VND/kWh | Buyer saves below | Developer and lender need, base case | Developer and lender need, workbook's basis | Can all agree? |
| --- | --- | --- | --- | --- |
| April's size limits | 1,700 | 1,810 | 2,040 | No |
| Cheapest plant | 1,530 | 1,610 | 1,840 | No |
| Cheapest plant, workbook's sunnier profile | 1,510 | 1,290 | 1,480 | Yes |

The base case corrects April's errors and takes panel wear and the battery's replacement cost from the project workbook; its other assumptions are April's. The workbook's basis adds eleven more of the workbook's assumptions, listed under "What moves the answer". Debt is 70%, or less where the lender's test (debt cover 1.3) needs it.

On EVN's prices since 1 November 2026 the buyer's limit drops to 1,200 to 1,280. Then no plant works on either basis; the closest misses by about 90 VND/kWh.

## April's size limits in detail

```mermaid
xychart-beta
    title "Contract strike within April's size limits, VND/kWh"
    x-axis ["Buyer saves below", "Case strike", "Needed, base case", "Needed, workbook"]
    y-axis 0 --> 2500
    bar [1700, 1820, 1810, 2040]
```

The plant is 4,800 kWp of solar with a 1,500 kW / 1,650 kWh battery. It delivers 6.76 GWh in its first year, 3.7% of the factory's use.

| Base case at a strike of 1,818 VND/kWh (5% below EVN), 70% debt | Result | Pass? |
| --- | --- | --- |
| Buyer's yearly bill against EVN | 0.78 billion VND more (+0.2%) | No |
| Developer's net present value at 8% real | $0.13M | Yes |
| Developer's return after tax and debt | 13.3% | — |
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
| Strike that just covers the debt payments | 3,900+ VND/kWh | 1,740 VND/kWh | Same reasons |

The April solve also compared a tariff in VND with equipment in USD, so power looked about 25,000 times dearer than the plant and every size went to its upper limit. It left out the battery's cost per kWh. This solve uses one currency and charges the battery in full.

## The three plants

The April case forced a battery and a minimum amount of solar. The two cheapest-plant runs drop the minimums and let the solver choose, up to the same upper limits.

|  | Solar | Battery | Cost to build | Developer NPV at the case strike |
| --- | --- | --- | --- | --- |
| April's size limits | 4,800 kWp | 1,500 kW / 1,650 kWh | $3.93M | $0.13M |
| Cheapest plant | 4,800 kWp | none | $3.60M | $0.52M |
| Cheapest plant, workbook's sunnier profile | 4,800 kWp | none | $3.60M | $1.40M |

Sizes are chosen to lower the cost of a factory that owns the plant itself, before any contract. Solar always goes to its upper limit, so a larger plant may be cheaper still. The battery stays at the smallest size allowed, and drops out when it may.

## What moves the answer

What the developer and lender need, in VND/kWh. **Bold: the buyer can pay it.**

| One change to the base case | April's size limits (buyer's limit 1,700) | Cheapest plant (buyer's limit 1,530) | Cheapest plant, workbook's sunnier profile (buyer's limit 1,510) |
| --- | --- | --- | --- |
| Base case | 1,810 | 1,610 | **1,290** |
| No panel wear (April case) | 1,750 | 1,560 | **1,250** |
| Battery replacement at 175 USD/kWh (April case) | 1,820 | 1,610 | **1,290** |
| 150 USD/kWp of site and other costs | 2,110 | 1,910 | 1,530 |
| 4 USD/kWp a year of other running costs | 1,880 | 1,690 | **1,350** |
| 10% of the solar cost set aside for replacements | 1,880 | 1,660 | **1,330** |
| 2% of output curtailed | 1,850 | 1,650 | **1,320** |
| Paid only for output left after grid losses | 1,900 | 1,690 | **1,350** |
| Panels lose 2% in the second year | 1,830 | 1,630 | **1,310** |
| Strike grows 5% a year, not 4% | 1,710 | **1,520** | **1,220** |
| Tax holiday, then lower rates to year 15 | 1,750 | 1,550 | **1,240** |
| Depreciation over 20 years, not 15 | 1,830 | 1,630 | **1,310** |
| Exchange rate 26,000 VND per USD | 1,850 | 1,650 | **1,320** |
| Return target 10% a year, not 8% above inflation | **1,630** | **1,450** | **1,160** |
| All eleven together: the workbook's basis | 2,040 | 1,840 | **1,480** |

Three workbook assumptions lower the need: a strike that grows 5% a year, the tax holiday and the 10% return target. The other eight raise it.

For the buyer, within April's size limits:

| Change | Buyer's yearly bill against EVN | Buyer saves below, VND/kWh |
| --- | --- | --- |
| As above | 0.78 billion VND more | 1,700 |
| Contract volume cut for grid losses (workbook) | 0.75 billion VND more | 1,700 |
| Today's EVN prices and hours, strike 5% below them | 3.78 billion VND more | 1,280 |

The last row of the second table keeps the battery's timing from the old peak hours. Moving its output to the new evening peak (17:30 to 22:30) would help the buyer; that needs a new solve.

## Please confirm

1. **Which basis to use.** The workbook's basis prices the eleven differences listed above. The main ones are site costs of $150/kWp, strike growth (4% or 5% a year) and the return target (8% above 4% inflation, or 10% a year in all). Not priced: how the battery ages and how the debt is repaid (items 4 and 8).
2. **Sunshine.** The April profile makes 1,426 kWh per kWp in the first year. The workbook expects 1,779. No plant works on both bases with April's.
3. **Tariff.** The case uses the workbook's EVN prices with morning and evening peaks. EVN prices and peak hours changed on 1 Nov 2026.
4. **Battery.** $200/kWh with everything included, and $120/kWh set aside over years 8 to 11 to replace it, both from the workbook. The workbook also has the battery lose about 2% a year; here it keeps its full capacity.
5. **Contract.** The buyer pays the market price (CFMP) plus losses and the grid charge of 523.34 VND/kWh, and tops the developer up from the market price (FMP) to the strike.
6. **Later years.** The buyer's limit is for the first year. It holds later only if EVN's prices grow as fast as the strike; the workbook has both at 5%.
7. **Strike.** 5% below the factory's average EVN price. The workbook has 1,800 VND/kWh for a DPPA, but is set to another contract, a 15% discount on the EVN price. Its own return and debt results are for that one.
8. **Debt.** 8.5% over 10 years in equal payments. The workbook shapes the payments to the yearly cash instead.
9. **Exchange rate.** 25,450 VND per USD, the contract basis. The workbook uses 26,000.

## How to repeat it

No web service or API key is needed.

```
python scripts/python/integration/build_saigon18_case_3_corrected_scenario.py
julia +lts --project=legacy/julia scripts/julia/solve_offline.jl scenarios/case_studies/saigon18/2026-12-26_saigon18_dppa-case-3_corrected.json artifacts/results/saigon18/2026-12-26_saigon18_dppa-case-3_corrected_results.json
python scripts/python/integration/analyze_saigon18_case_3_corrected.py
python scripts/python/integration/generate_saigon18_case_3_corrected_report.py
```

The analysis also reads the two runs without minimum sizes, which the first command writes to `scenarios/generated/saigon18/`. Solve them the same way. All results are in [2026-12-26-dppa-case-3-corrected.json](2026-12-26-dppa-case-3-corrected.json).
