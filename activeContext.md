# Active Context

> **Convention:** keep this file slim — current state only (target < ~150 lines).
> Rotate finished-work history into `docs/worklog/`. Full pre-2026-06-12 log:
> [`docs/worklog/2026-06-12-activecontext-archive.md`](docs/worklog/2026-06-12-activecontext-archive.md).
> July 2026 deck verification (completed 2026-06-26, all 5 phases): rotated to
> [`docs/worklog/2026-07-04-july-deck-verification-archive.md`](docs/worklog/2026-07-04-july-deck-verification-archive.md).

**Earlier:** last mile and physical truth (2026-08-19), rotated to
[`docs/worklog/2026-08-19-last-mile-archive.md`](docs/worklog/2026-08-19-last-mile-archive.md);
architecture sprint (2026-09-02), rotated to
[`docs/worklog/2026-09-02-architecture-sprint-archive.md`](docs/worklog/2026-09-02-architecture-sprint-archive.md).

## Parked numbers (2026-12-25, branch `coop/parked-numbers`, not merged)

Goal: let the owner take or leave each bug fix that moves a number. Each fix has its own commit and test.

- [x] Re-measure every known bug, before and after
- [x] Fix commits; golden files, baselines, `data/` and existing reports untouched
- [x] Reviewed by a second Claude agent (not agy); its confirmed findings are fixed in follow-up commits
- [ ] Owner picks the commits to take, then the affected reports are rerun or marked superseded

**Take these together, in this order**
- Case 3 price: `4b31ba1`, `08f4ed0`, `9a389bc`
- Deck calibration: `fe80548`, `1aaf854`
- Factory A demand: `5a8a13b`, `b644680`
- Tariff comparison: `703f412`, `02c5a04`, `01339df` (never `703f412` alone: it overwrites negotiated prices)
- Skip `ae16299` and its revert `7ea21c9`: no real run was affected

**Open, no fix made**
- `dppa_case_3.py` (`load_saigon18_cfmp_series`, `load_saigon18_fmp_series`): the source series is already in VND/kWh but is divided by 1,000. Fixing only this overpays the developer, because phase F also adds the market price and grid charge to the strike.
- Case 3 phase F and the deck calibration include PySAM's default construction financing, sized for a plant of about 100 MW. `zero_reference_plant_defaults=True` also removes ordinary costs such as insurance and debt fees.
- `build_saigon18_dppa_case_3_phase_c.py`: prices the battery's energy capacity at $0/kWh, and mixes VND energy prices with USD equipment costs. Needs a new solve.
- `generate_dppa_case_3_final_report.py` and the phase G note have old results typed into their text, so a rerun contradicts itself.
- `pvwatts_battery.py`: `battery_can_grid_charge` is never passed to PySAM, and `equity_irr_fraction` uses cash before income tax.
- `webapp/service.py`: the solve cache does not notice a policy file edited in place.
- `sweep_56.py`: runs 44 scenarios, not 56. Needs the deck's strike list.
- `5cd052e` commit message: PV output was not blank before the fix; the other five columns were.

## Slop audit (2026-12-25)

Goal: less code, exactly the same results.

**Plan**
- [x] Read every Python source, script and test against a list of slop types; a second agent tried to refute each finding
- [x] One copy of the report blocks, template loop, finance inputs, scenario builders and command lines
- [x] Split the files over 1,000 lines; an invariant test now holds the cap
- [x] Fix the bugs that move no number, failing test first
- [x] Compare every script's output with the starting commit

**Results**
- Net 1,384 lines removed across `src`, `scripts` and `tests`; no number moved, and golden files, baselines and `data/` are untouched.
- `dppa_case_2.py` is now four modules (`_definition`, `_decision`, `dppa_settlement_design.py`), `dppa_samsung_ttc.py` two (`_inputs`), and the CEBA runners moved to `ceba_deck/ceba_runners.py`. Old import paths still work.
- Case 2 pages now show their math, limits and errors sections; request errors no longer contain the API key; a crashed analysis marks its web run "error".
- Portable suite: 815 passed, 21 deselected, 2 xfailed; coverage 88% on Windows.

**Known bugs, not fixed because the fix moves a number** (owner to decide)
- `bess_dispatch_analysis.py` (`load_regime_tou_periods`), `run_tou_comparison.py`: the legacy tariff regime is ignored
- `sensitivity_sweep.py` (`compute_equity_irr`): equity is netted against year 1; strike never enters the IRR
- `two_part_tariff_sensitivity.py` (`pilot_case`): the pilot capacity rate falls outside the sweep
- `tou_financial_delta.py` (`FINANCIAL_KEYS`): the energy-cost, lifecycle-cost and NPV names do not match, so those deltas are empty
- `generate_cross_project_dashboard.py`, `generate_dppa_case_3_final_report.py`: 1000x unit labels
- `build_saigon18_dppa_case_3_phase_c.py`: grid emissions factor far too low
- `analyze_saigon18_dppa_case_3_phase_{e,f,g}.py`: wrong keys and hour index, so NPV and several totals are empty or zero
- `dppa_case_3.py` (`_compute_weighted_evn_from_tou`): weighted tariff ignores load and treats Saturday as off-peak
- `procurement.py` (`load_tariff_rates`): the tariff loader always falls back to a flat rate
- `pvwatts_battery.py`: degradation is ignored; an uncached site silently uses another site's weather
- `preprocess.py`: only the first PV array gets Vietnam costs; `webapp/service.py` (`solve_relevant_hash`): the solve cache ignores policy data versions
- `run_factory_a_pysam.py`, `calibrate_cases.py`, `ceba_runners.py` C02 and C06, `july_runners.py` buyer-vs-BAU checks: simplified or hardcoded results
- `sweep_56.py`: runs 44 scenarios, not 56; `generate_bess_economics_report.py`: the CAPEX bar of the tornado chart is inverted
- `extract_excel_inputs.py`: a blank PV size falls back to a value 1000x too large; `ingestion/synthesize.py`: still calls the expired API domain

## Faster checks (2026-12-25)

Goal: shorter waits for agents and CI, and no more red weekly runs.

**Plan**
- [x] Find why the weekly CI run kept failing, and stop it recurring
- [x] Measure the suite, then speed up what costs most
- [x] Try a pip cache in CI: dropped, most of the install time is unpacking
- [x] Time three runs before and after

**Results**
- CI was red on every push and weekly run from 2026-09-14 to 2026-12-21 because a review date in `docs/regulatory-watch.md` had passed. The 23 Dec commit moved the dates, so it would have gone red again on 2027-01-19. The dates now have their own CI job: pushes warn, only the weekly run fails.
- The full local gate (ruff, mypy, suite in three parts) went from 130, 107 and 98 s to 64, 64 and 58 s, mostly from a cheaper coverage tracer that records the same lines. CI's 3.10 leg cannot use it.
- Portable suite: 821 passed, 21 deselected, 2 xfailed.

**For the owner:** `export_rules` and `regimes` are due for review by 2027-01-18.

## Environment
- PySAM 7.1.0 + python-pptx 1.0.2 live in the repo **`.venv` (Python 3.12)** — use `.venv\Scripts\python.exe` for PySAM/PVWatts, the deck pipeline, and the test suite. System Python 3.14 has no PySAM wheel (code falls back to a synthetic profile).
- Tests: `.\tests\run_all_tests.ps1` (PowerShell runner) or `pytest tests/python/...`.
- **Gotcha:** an unrelated global `PYTHONPATH` (pointing at a `hermes-agent` venv) can shadow the repo `.venv`'s own `fastapi`/`pydantic` install and break webapp tests with `ModuleNotFoundError: pydantic_core._pydantic_core`. Run with `PYTHONPATH=` cleared, and set `PYTHONPATH=src/python` only when invoking `uvicorn`/scripts directly (not needed for pytest, which installs the package).
- **Security:** an NREL API key committed historically (commits 3911032, b14bc0b) has not been confirmed rotated as of 2026-07-24 — see README.md's "API key rotation required" note.

## Known pre-existing test failures (backlog, out of scope)

As of 2026-08-19, two remain `@pytest.mark.xfail(strict=False)`:

- `tests/python/analysis/test_samsung_ttc_parity.py::test_samsung_parity_full_tree_within_bar`
- `tests/python/analysis/test_samsung_ttc_parity.py::test_samsung_parity_is_bit_exact`

Both are the Samsung parity divergence (developer_irr 0.0289 vs golden None, max rel diff 1.123) reproducing at `fd8ceaf` predating webapp work. The capacity-factor gate is now passing on the tracked resource.

## Decree 243/2026 ingestion (2026-07-18)

The rooftop-solar surplus export cap was raised from 20% to 50% by Decree 243/2026/ND-CP (effective 2026-06-26). Fixed by manifest flip to `vn_export_rules_2026_decree243.json` (`max_export_fraction: 0.50`) and regime plumbing; `decree_57_2025_legacy` preserves pre-2026 results.
