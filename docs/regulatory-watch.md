# Regulatory Watch

Tracks which regulation governs each `data/vietnam/*.json` file and whether the
active file is current. Whenever a `research/` brief lands documenting a
regulatory change, add or update a row here in the same commit. A row whose
Status is `STALE` blocks new client-facing analysis that relies on that file
until it is refreshed.

CI reads the `Next review` dates (`scripts/python/reopt/check_review_dates.py`).
Once a date has passed, pushes show a warning and the weekly `review-dates` job
fails; the test jobs do not.

| Manifest key | Active file | Governing instrument(s) | Known supersession | Status | Last verified | Next review |
|---|---|---|---|---|---|---|
| tariff | vn_tariff_2026_decision2892.json | Decision 2892/QD-BCT (rates, eff. 2026-11-01), Decision 1305/QD-EVN (average price), Decision 963/QD-BCT (TOU windows), Decision 14/2025 (structure), Decree 146/2025 (two-part trial) | Supersedes Decision 1279/QD-BCT rates and the 2,204.0655 average price in vn_tariff_2025.json | CURRENT | 2026-12-23 | 2027-02-01 |
| tech_costs | vn_tech_costs_2025.json | Market price surveys | — | UNVERIFIED (reviewed 2026-12-23, values kept; see note) | 2026-02-18 | 2027-03-23 |
| financials | vn_financial_defaults_2025.json | CIT Law 67/2025/QH15 (eff. 2025-10-01) — standard rate 20%, plus 15% micro / 17% small-enterprise rates | Law 67/2025/QH15 supersedes the prior CIT law | CURRENT | 2026-08-13 | 2027-02-13 |
| emissions | vn_emissions_2024_official.json | Official Letter 11232/BNNMT-BDKH (2026-09-30): 2024 factor 0.6187 tCO2/MWh | Replaces the 0.681 HUST study estimate in vn_emissions_2024.json. Letter read from a legal-database reproduction, not the signed original | CURRENT | 2026-12-23 | 2027-06-23 |
| export_rules | vn_export_rules_2026_decision2946.json | Decree 243/2026 (amends Decree 57/2025, Decree 58/2025); Decision 2946/QD-BCT (solar ceiling prices, eff. 2026-11-05) | Supersedes the Decision 988/QD-BCT ceiling prices in vn_export_rules_2026_decree243.json. The 2025 market average (844.8 VND/kWh) would replace the 671 surplus price | STALE — surplus price only | 2026-12-26 | 2027-02-01 |
| regimes | vn_regime_registry_2026.json | Repo-defined bundles over the above | — | CURRENT — but the Decision 963 hours apply to bills only from 2026-11-01, not 2026-04-22 | 2026-12-26 | 2027-06-26 |
| deal_defaults | vn_deal_defaults_2026.json | Repo-defined deal seeds | 2026-07-26 (v2026.2): wrapped in the standard `{_meta, data}` envelope so `load_vietnam_data()` reads it; added `data.dppa_settlement` (adder + KPP loss, seeded from `integration/settlement.py`'s previously code-only constants). No numeric values changed. | CURRENT | 2026-08-01 | 2027-02-01 |
| market_prices | vn_market_prices_2026.json | Decree 243/2026 surplus purchase rate (proxy wholesale reference) | — | PROXY — no published hourly FMP/CFMP series ingested | 2026-08-13 | 2027-02-13 |

Reviewed 2026-12-26, against the signed texts of [Decree 243][d243], [Decision 963][d963]
and [Decision 2946][d2946], and the [consolidated Decree 58][vbhn52]:
- `export_rules`, own-use rooftop solar (Decree 58 Art. 14 as amended): the 50% surplus
  cap, the agreement to go above it until 2030-12-31, the sale of battery output, the
  price rule and the licence match. The 50% is taken from output calculated from
  irradiance (Art. 14(3)), not from metered generation.
- `export_rules`, private-wire DPPAs (Decree 57 Art. 6 as amended by Decree 243 Art. 1(6)):
  the parties now negotiate the contract price freely. The ceiling prices limit only the
  surplus sold to EVN, not the contract price. Rooftop surplus is capped at 50% of actual output, and this article gives no
  agreement to go above it.
- `export_rules`, ceiling prices: Decision 2946 changed them from 2026-11-05. The
  Central values in vn_export_rules_2026_decree243.json never matched [Decision 988][d988] either. VND/kWh, before VAT,
  North / Central / South:

  | Solar plant | Previous file | Decision 988 (2025) | Decision 2946 (active file) |
  |---|---|---|---|
  | Ground | 1382.7 / 1197.0 / 1012.0 | 1382.7 / 1107.1 / 1012.0 | 1591.02 / 1293.17 / 1104.32 |
  | Floating | 1685.8 / 1457.0 / 1228.2 | 1685.8 / 1336.1 / 1228.2 | 1939.74 / 1560.63 / 1340.21 |
  | Ground with battery | 1571.98 / 1360.92 / 1149.86 | 1571.98 / 1257.05 / 1149.86 | 1813.48 / 1469.90 / 1254.97 |
  | Floating with battery | 1876.57 / 1621.85 / 1367.13 | 1876.57 / 1487.18 / 1367.13 | 2120.31 / 1703.21 / 1461.39 |

- `export_rules`, surplus price: the market operator (NSMO) put the 2025 average at
  844.8 VND/kWh in letter 205 of 2026-01-16, which applies to 2026. This comes from a
  [newspaper report][tn844]; the letter itself was not found. The file, `market_prices`
  and several code defaults still use 671.
- `export_rules`, battery conditions: Decision 988 listed 10% of capacity, 2 hours and a
  charging share of 5% of the plant's output. Decision 2946 keeps only the first two, so
  the active file sets the third to 0.
- `export_rules`, eligibility: Decree 243 allows every renewable source in the Electricity
  Law, more than the solar, wind and biomass listed. It does not mention the 10 MW minimum
  for grid DPPAs; Decree 57 itself was not read.
- Other copies of the old ceilings: `vn_deal_defaults_2026.json`, the tariff file (which
  the Samsung model reads), the 1,012 default in `procurement.py` and `settlement.py`, and
  1,149.86 in `scripts/python/reopt/dppa_settlement.py` and `generate_cross_project_dashboard.py`.
- `regimes`: the Decision 963 hours match. The decision is in force from 2026-04-22
  (Art. 3), but bills changed only [from 2026-11-01][hours], with the Decision 2892 prices.

[d243]: https://moit.gov.vn/upload/2005517/20260630/243_2026_ND-CP_26062026-signed_c54c4.pdf
[d963]: https://moit.gov.vn/upload/2005517/20260423/1_QD-BCT_2026_963_30f7a.pdf
[d2946]: https://moit.gov.vn/upload/2005517/20261109/quyet-dinh-2946-qd-bct-khung-gia-mat-troi-2026_b3560.pdf
[vbhn52]: https://storage-vnportal.vnpt.vn/gov-tnn/7350/FileQuanTriTinTuc/VBHN%2052%20Nghi%20dinh%2058%20va%20ND%20243%2030.6.pdf
[d988]: https://vepg.vn/wp-content/uploads/2025/08/988_QD-BCT_659929.doc
[tn844]: https://thanhnien.vn/dien-mat-troi-du-duoc-ban-len-luoi-voi-gia-bao-nhieu-dong-mot-kwh-185260627160423229.htm
[hours]: https://lsvn.vn/dieu-chinh-khung-gio-cao-diem-binh-thuong-thap-diem-trong-bieu-gia-ban-le-a182076.html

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
