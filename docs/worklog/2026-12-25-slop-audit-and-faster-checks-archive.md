# Slop audit and faster checks (2026-12-25)

Rotated from `activeContext.md` on 2027-01-02; every item was done. The list "Known bugs, not fixed because the fix moves a number" remains in `activeContext.md` for the owner.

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
