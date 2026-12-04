# REopt PySAM VN

Techno-economic optimization and finance modeling for solar, wind, storage and corporate PPA projects in Vietnam. One deal descriptor (`DealConfig`) drives two analysis modes: buyer-side REopt sizing and dispatch, and developer-side PySAM finance with CfD settlement.

```mermaid
flowchart LR
    Deal["DealConfig<br/>load, tariff, capex, contract terms"]
    VN["Vietnam defaults<br/>EVN TOU, Decree 243, CIT, FX"]
    On["run_onsite<br/>REopt PV + BESS vs EVN TOU"]
    Off["run_offsite_dppa<br/>PySAM finance, CfD settlement, strike search"]
    OnRes["OnsiteResult"]
    OffRes["OffsiteDppaResult"]
    Out["Reports, workbooks, decks"]

    Deal --> VN
    VN --> On
    VN --> Off
    On --> OnRes --> Out
    Off --> OffRes --> Out
```

## Analysis modes

| Mode | What it does | Entry point |
|---|---|---|
| Onsite (BTM) | REopt sizes PV and BESS against the EVN time-of-use tariff and the site load | `run_onsite(deal_config)` returns `OnsiteResult` |
| Offsite (DPPA) | PySAM developer finance, CfD settlement and a strike-price search | `run_offsite_dppa(deal_config)` returns `OffsiteDppaResult` |

```python
from reopt_pysam_vn.analysis import DealConfig, run_onsite, run_offsite_dppa
```

The CLI mirrors the same two modes:

```powershell
python -m reopt_pysam_vn.analysis onsite --input scenarios/templates/vn_commercial_rooftop_pv.json
python -m reopt_pysam_vn.analysis offsite --input scenarios/case_studies/saigon18/2026-03-20_scenario-a_fixed-sizing_evntou.json
```

An offsite run needs either an `extracted` payload (the `*_extracted_inputs.json` dict) or an 8760-hour `loads_kw` series in `deal_config.load`. The per-deal modules under `integration/` (`dppa_case_1/2/3`, `dppa_samsung_ttc`, `ninhsim_solar_storage_60pct`) are the registered orchestration engines behind the public API, not direct entry points.

## Quick start

Python 3.10 or newer is the primary path. REopt web API calls need a free NREL key; set it in the environment or in a git-ignored `NREL_API.env` (see `NREL_API.env.example`).

```powershell
python -m pip install -e ".[webapp,dev]"
$env:NREL_DEVELOPER_API_KEY = "your-key"
$env:NREL_DEVELOPER_EMAIL   = "your-email"

# Localhost UI
python -m reopt_pysam_vn.webapp
```

The legacy Julia layer under `legacy/julia/` remains for offline solves and the Decree 57/243 export-cap constraint. It is not on the primary path and CI does not run it.

## Repository layout

| Path | Contents |
|---|---|
| `src/python/reopt_pysam_vn/analysis/` | Public API: `DealConfig`, both run functions, CLI |
| `src/python/reopt_pysam_vn/reopt/` | REopt preprocessing and web API client |
| `src/python/reopt_pysam_vn/pysam/` | PySAM finance models |
| `src/python/reopt_pysam_vn/integration/` | Case-specific orchestration engines |
| `src/python/reopt_pysam_vn/webapp/` | FastAPI localhost UI |
| `data/vietnam/` | Versioned tariff, cost, finance, emissions and export-rule data |
| `scenarios/templates/` | Four pre-filled Vietnam scenarios (rooftop, industrial, offgrid, hospital) |
| `scripts/python/{reopt,pysam,integration}/` | Canonical workflow scripts |
| `legacy/julia/` | Archived Julia preprocessing and local solve layer |
| `docs/` | Architecture, data layer, pitfalls, scenarios, testing |
| `tests/python/` | Portable pytest suite plus gzipped fixtures |
| `examples/` | Tracked golden runs and sample reports |

## What the Vietnam layer changes

The preprocessing step applies Vietnam defaults before `Scenario()` construction, in both Python and Julia with identical output:

- Builds an 8760-hour TOU rate series from EVN tariff data.
- Zeros US federal incentives (ITC, MACRS, rebates) that REopt applies by default to non-US sites.
- Sets CIT, discount rates, analysis period, the grid emission factor and regional PV/wind/battery/generator costs.
- Applies Decree 243/2026 export rules: 50% generation cap, surplus purchase rate and DPPA terms.
- Never overwrites a value the caller already set.

Vietnam data files carry a `_meta` envelope. To update policy, add a new versioned file and change one line in `manifest.json`; code reads only the `data` block.

## Testing

```powershell
.\tests\run_all_tests.ps1              # all four layers
.\tests\run_all_tests.ps1 -SkipLayer4  # fast: data, unit and cross-language checks
pytest tests/python                    # the CI suite
```

The portable suite last reported 709 passed, 21 deselected and 2 xfailed, with an 82% coverage floor. CI runs weekly against a pinned dependency set. Check `gh run list --limit 3` before treating a change as green.

## Generated outputs

Solve results (`artifacts/`), HTML reports (`reports/*.html`) and decks (`present/`, `reports/decks/`) are local-only and git-ignored. Tracked reference material lives in `examples/`, `reports/*.md` and `tests/baselines/`.

## Security note

An NREL Developer API key was committed in early commits and remains recoverable from git history. Rotate the key in the NREL Developer Network account page and update your local `NREL_API.env`. History rewrite is not planned; rotation is the fix.

## References

- [REopt.jl](https://github.com/NREL/REopt.jl)
- [REopt API docs](https://developer.nlr.gov/docs/energy-optimization/reopt/v2/)
- [PySAM](https://github.com/NREL/pysam)
