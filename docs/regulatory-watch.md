# Regulatory Watch

Tracks which regulation governs each `data/vietnam/*.json` file and whether the
active file is current. Whenever a `research/` brief lands documenting a
regulatory change, add or update a row here in the same commit. A row whose
Status is `STALE` blocks new client-facing analysis that relies on that file
until it is refreshed.

CI reads the `Next review` dates (`scripts/python/reopt/check_review_dates.py`).
From 14 days before a date, every push shows a warning. Once the date has
passed, the weekly `review-dates` job fails; the test jobs and pushes do not.

| Manifest key | Active file | Governing instrument(s) | Known supersession | Status | Last verified | Next review |
|---|---|---|---|---|---|---|
| tariff | vn_tariff_2026_decision2892.json | Decision 2892/QD-BCT (rates, eff. 2026-11-01), Decision 1305/QD-EVN (average price), Decision 963/QD-BCT (TOU windows), Decision 14/2025 (structure), Decree 146/2025 (two-part trial) | Supersedes Decision 1279/QD-BCT rates and the 2,204.0655 average price in vn_tariff_2025.json | CURRENT | 2026-12-23 | 2027-02-01 |
| tech_costs | vn_tech_costs_2025.json | Market price surveys | — | UNVERIFIED (reviewed 2026-12-23, values kept; see note) | 2026-02-18 | 2027-03-23 |
| financials | vn_financial_defaults_2025.json | CIT Law 67/2025/QH15 (eff. 2025-10-01) — standard rate 20%, plus 15% micro / 17% small-enterprise rates | Law 67/2025/QH15 supersedes the prior CIT law | CURRENT | 2026-08-13 | 2027-02-13 |
| emissions | vn_emissions_2024_official.json | Official Letter 11232/BNNMT-BDKH (2026-09-30): 2024 factor 0.6187 tCO2/MWh | Replaces the 0.681 HUST study estimate in vn_emissions_2024.json. Letter read from a legal-database reproduction, not the signed original | CURRENT | 2026-12-23 | 2027-06-23 |
| export_rules | vn_export_rules_2026_decree243.json | Decree 243/2026 (amends Decree 57/2025, Decree 58/2025) | Cap raised 20%→50% (fixed 2026-07-18); prior-year FMP average for the new surplus pricing formula not yet published — surplus rate stays at 671 VND/kWh pending EVN/NSMO publication | CURRENT — surplus-rate figure PENDING publication of the prior-year average | 2026-07-18 | 2027-01-18 |
| regimes | vn_regime_registry_2026.json | Repo-defined bundles over the above | — | CURRENT | 2026-07-18 | 2027-01-18 |
| deal_defaults | vn_deal_defaults_2026.json | Repo-defined deal seeds | 2026-07-26 (v2026.2): wrapped in the standard `{_meta, data}` envelope so `load_vietnam_data()` reads it; added `data.dppa_settlement` (adder + KPP loss, seeded from `integration/settlement.py`'s previously code-only constants). No numeric values changed. | CURRENT | 2026-08-01 | 2027-02-01 |
| market_prices | vn_market_prices_2026.json | Decree 243/2026 surplus purchase rate (proxy wholesale reference) | — | PROXY — no published hourly FMP/CFMP series ingested | 2026-08-13 | 2027-02-13 |

Reviewed 2026-12-23:
- `tariff`: Decision 2892/QD-BCT sets the average price at 2,159.9037 VND/kWh
  from 2026-11-01. The published rates are not the old multipliers times the new
  average: every category is 0.02 lower except EV charging, which is unchanged.
  The next review is three months after the effective date.
- `emissions`: the official 2024 factor is 0.6187 tCO2/MWh, down from 0.6592 for
  2023. The 2025 factor is not yet published.
- `tech_costs`: no primary Vietnam cost survey was found, so the values are
  unchanged and the row stays `UNVERIFIED`. Secondary reports suggest they are
  high: about VND 12 million/kW for rooftop solar (MOIT proposal) and about
  USD 140/kWh for a 4-hour utility battery (IRENA, global, 2025). Confirm against
  supplier quotes before client use.

Every other row is due six months after its last verification unless noted.

Reviewed 2026-08-13:
- `financials`: the standard CIT rate remains 20% under Law No. 67/2025/QH15
  (enacted 2025-06-14, effective 2025-10-01), which additionally introduces 15%
  (micro-enterprise) and 17% (small-enterprise) rates — confirmed against the
  PwC and EY Vietnam corporate-tax summaries.
- `market_prices`: added as a PROXY — no published hourly FMP/CFMP series has
  been ingested; the wholesale reference is the Decree 243/2026 surplus
  purchase rate (671 VND/kWh).
