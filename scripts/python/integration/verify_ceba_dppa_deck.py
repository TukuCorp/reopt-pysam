"""Deck verification orchestrator (parametrized over ``DeckConfig``).

Loads the registry from the deck's configured ``registry_module``
(defaults to ``integration.ceba_deck.deck_checks`` for the CEBA deck;
``integration.ceba_deck.july_deck_checks`` for the July deck), dispatches
each ``Check``'s ``repo_fn`` (either a data-file lookup or a Python function
call), fills ``repo_value`` / ``delta_pct`` / ``verdict`` / ``takeaway``, and
writes the results to the configured ``results_json`` path.

Usage (from repo root):
    # CEBA deck (default; same behavior as the committed CEBA pipeline)
    .venv/Scripts/python.exe scripts/python/integration/verify_ceba_dppa_deck.py

    # July 2026 deck
    .venv/Scripts/python.exe scripts/python/integration/verify_ceba_dppa_deck.py --deck july

    # Override output path
    .venv/Scripts/python.exe scripts/python/integration/verify_ceba_dppa_deck.py --out reports/custom.json

    # Subset of checks (by id)
    .venv/Scripts/python.exe scripts/python/integration/verify_ceba_dppa_deck.py --ids A04_combined_dppa_fees B01_simulation_5line_total_evnbill

The script is intentionally a single file: it is a verification harness, not
a library. Adding a new check is a one-line change in the registry module
and a small entry in ``CEBA_RUNNERS`` here (for B-bucket settlement /
PySAM checks) — A-bucket and C-bucket checks need no per-check code.

Exit codes: 0 = success, 2 = unhandled exception in a check (results JSON
still written; the failing check carries an error verdict).
"""

from __future__ import annotations

import argparse
import importlib
import json
import math
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

REPO_ROOT = Path(__file__).resolve().parents[3]
SRC_PYTHON = REPO_ROOT / "src" / "python"
SCRIPTS_PYTHON = REPO_ROOT / "scripts" / "python"
REPORTS_DIR = REPO_ROOT / "reports"

for path in (str(SRC_PYTHON), str(SCRIPTS_PYTHON)):
    if path not in sys.path:
        sys.path.insert(0, path)

from integration.ceba_deck.ceba_runners import (  # noqa: F401  re-exported
    CEBA_RUNNERS,
    resolve_data_vietnam,
    run_B04_pretax_delivered_cost_per_kwh,
)
from integration.ceba_deck.deck_config import get_deck

if TYPE_CHECKING:  # pragma: no cover - annotation-only; Check is loaded dynamically at runtime
    from integration.ceba_deck.deck_checks import Check


def _load_registry(config):
    """Import the registry module declared by ``config.registry_module`` and
    return ``(Check, CHECKS, all_rows)`` plus, for the CEBA deck, ``KNOWN_GAPS``.
    """
    module = importlib.import_module(config.registry_module)
    # The Check dataclass and CHECKS are the only mandatory members.
    Check = module.Check
    CHECKS = module.CHECKS
    all_rows = module.all_rows
    KNOWN_GAPS = getattr(module, "KNOWN_GAPS", [])
    return Check, CHECKS, all_rows, KNOWN_GAPS


def _load_july_runners():
    """Return the July-deck runner dispatch, or an empty dict.

    The July registry's check ids (J_A*, J_B*, J_C*) live in
    ``ceba_deck.july_runners.JULY_RUNNERS``. For non-July decks the orchestrator
    never consults this dict (the J_* ids are not in any other registry), so
    the dict is empty for those runs.
    """
    try:
        from integration.ceba_deck.july_runners import JULY_RUNNERS as JR
    except Exception:  # noqa: BLE001
        return {}
    return dict(JR)


# --------------------------------------------------------------------------
# DEC-007 method+direction checks
# --------------------------------------------------------------------------
# Per the brainstorm: the deck's Case 5 / Case 6 numbers (seller equity IRR,
# min DSCR) and the related directional claims (oversized BESS dips DSCR,
# bankability floor) cannot be exactly reproduced from disclosed inputs. The
# engine + PySAM proxy with proxy CAPEX do not produce a financeable project
# at the deck's stated strike 2,000 VND/kWh. The deck's 16.9% / 26.9% IRR and
# 1.14x / 1.50x DSCR require undisclosed CAPEX / BESS sizing inputs.
#
# Per DEC-007, the verdict for these checks is method+directional only and
# must NEVER be forced to bad even when the numeric delta is large.
# classify() routes any check id in this set to info with a method-level note.
DEC_007_METHOD_DIRECTIONAL_CHECKS: set[str] = {
    # B-bucket Case 5/6 finding checks
    "B11_case5_seller_irr",
    "B12_case5_min_dscr",
    "B13_case6_seller_irr",
    "B14_case6_min_dscr",
    # C-bucket directional claims resting on Case 5/6 PySAM behavior
    "C04_oversized_bess_dscr_dip",
    "C05_bankability_floor",
}


# --------------------------------------------------------------------------
# Calibrated-checks set (per-deck, pluggable via DeckConfig registry)
# --------------------------------------------------------------------------
# Some decks carry a set of checks whose numeric target was solved-for by
# design (e.g. Case 5/6 seller IRR in the July deck — the calibration phase
# back-solves CAPEX so the model exactly reproduces the deck's IRR). These
# checks still get a verdict — but it is a distinct "calibrated" tier that
# signals: "the deck value was the solver's target; the model is consistent
# with that target by construction; treat as a successful calibration, not a
# numeric match." Independent checks (the other 5 Case 5/6 metrics, the
# sweep) still get the standard ±1% / 1-5% / >5% verdict.
#
# Each registry module can declare its own CALIBRATED_CHECKS set. The CEBA
# registry (DEC-007 method+directional) does not use this — its Case 5/6
# values cannot be calibrated (no solver; the proxy CAPEX is fixed). The
# July registry declares JULY_CALIBRATED_CHECKS in july_deck_checks.py.
def _get_calibrated_checks() -> set[str]:
    try:
        module = sys.modules.get("integration.ceba_deck.july_deck_checks")
    except Exception:  # noqa: BLE001
        return set()
    if module is None:
        try:
            module = importlib.import_module("integration.ceba_deck.july_deck_checks")
        except Exception:  # noqa: BLE001
            return set()
    return getattr(module, "JULY_CALIBRATED_CHECKS", set())


# --------------------------------------------------------------------------
# Verdict classifier
# --------------------------------------------------------------------------
def classify(check: Check, repo_value: Any, delta_pct: float | None) -> tuple[str, str]:
    """Apply DEC-004 (±1% rule) + DEC-007 (method+directional) + DEC-008
    (citation-preserving reconcile) + the per-deck "calibrated" tier.

    Returns (verdict_icon, takeaway).

    Verdict set: ok | warn | info | bad | skip | err | **calibrated** (new).
    "calibrated" is reserved for checks where the deck's numeric target was
    the solver's objective — by construction the model hits it; the verdict
    records that fact, not a numeric comparison.
    """
    # DEC-007 first: route the entire CEBA Case 5/6 family to method+directional info.
    if check.id in DEC_007_METHOD_DIRECTIONAL_CHECKS:
        deck_str = f"{check.deck_value}" if check.deck_value is not None else "n/a"
        repo_str = f"{repo_value}" if repo_value is not None else "n/a"
        return (
            "info",
            f"Method-level (DEC-007): deck claim {deck_str} {check.deck_unit} cannot be reproduced exactly from disclosed inputs. "
            f"PySAM proxy with proxy CAPEX does not cashflow at the deck's stated strike 2,000 VND/kWh; the deck's exact figures require undisclosed CAPEX / BESS sizing / FMP / revenue assumptions. "
            f"Repo observation: {repo_str}.",
        )
    # Per-deck "calibrated" tier: deck value was the solver's target.
    calibrated_checks = _get_calibrated_checks()
    if check.id in calibrated_checks:
        deck_str = f"{check.deck_value}" if check.deck_value is not None else "n/a"
        repo_str = f"{repo_value}" if repo_value is not None else "n/a"
        return (
            "calibrated",
            f"Calibrated: deck value {deck_str} {check.deck_unit} is the solver's target by construction (DEC-001, "
            f"DEC-004). Repo model with solved CAPEX returns {repo_str} — match by design. "
            f"Treat the other Case 5/6 metrics (independent of the solver target) as the consistency checks.",
        )
    if check.deck_citation and delta_pct is not None and abs(delta_pct) > 0.01:
        return (
            "warn",
            f"Deck cites a source; repo value differs by {delta_pct:+.2%}. Reconcile: deck = {check.deck_value!r} ({check.deck_citation}); repo = {repo_value!r}.",
        )
    if check.deck_value is None or repo_value is None:
        return ("skip", "missing value for either deck or repo")
    if delta_pct is None:
        # qualitative
        return ("info", f"qualitative: deck says {check.deck_value!r}; repo shows {repo_value!r}")
    if abs(delta_pct) <= 0.01:
        return ("ok", f"match within ±1% (delta {delta_pct:+.3%})")
    # DEC-004 strict: 1-5% is NOT "neutral info" — it is a real arithmetic
    # gap the colleague should look at. Map to warn so it shows up in the
    # bucket verdict table distinct from clean matches.
    if abs(delta_pct) <= 0.05:
        return ("warn", f"delta {delta_pct:+.2%} (1-5% — review; below the bad threshold but not a clean match)")
    return ("bad", f"delta {delta_pct:+.2%} — investigate")


def _safe_pct(numerator: float, denominator: float) -> float | None:
    if denominator == 0 or math.isnan(denominator) or math.isinf(denominator):
        return None
    return numerator / denominator


# --------------------------------------------------------------------------
# Per-check execution
# --------------------------------------------------------------------------
def run_check(check: Check, extra_runners: dict | None = None) -> Check:
    """Resolve repo_fn, compute repo_value, classify verdict.

    ``extra_runners`` is the per-deck runner dispatch loaded by the caller —
    for the July deck, this is ``JULY_RUNNERS`` from ``july_runners.py``; for
    the CEBA deck, this is empty. The merged lookup is
    ``CEBA_RUNNERS | extra_runners`` so CEBA check ids resolve via the
    inline CEBA runners and J_* ids resolve via the July module.
    """
    merged_runners: dict = CEBA_RUNNERS
    if extra_runners:
        merged_runners = {**CEBA_RUNNERS, **extra_runners}
    # Known scenario runner
    if check.id in merged_runners:
        try:
            outcome = merged_runners[check.id](check)
        except Exception as exc:  # noqa: BLE001
            check.verdict = "err"
            check.takeaway = f"runner raised: {exc.__class__.__name__}: {exc}"
            check.notes["traceback"] = traceback.format_exc(limit=3)
            return check
        if outcome.get("skipped"):
            check.repo_value = None
            check.verdict = "skip"
            check.takeaway = f"out of scope / skipped: {outcome.get('reason', '')}"
            check.notes["skipped"] = True
            return check
        repo_value = outcome.get("value")
        check.repo_value = repo_value
        check.notes["extra"] = outcome.get("extra", {})
    elif check.repo_fn.startswith("data.vietnam."):
        try:
            repo_value = resolve_data_vietnam(check.repo_fn)
        except Exception as exc:  # noqa: BLE001
            check.verdict = "err"
            check.takeaway = f"data lookup raised: {exc}"
            return check
        check.repo_value = repo_value
    else:
        check.verdict = "err"
        check.takeaway = f"no runner registered for repo_fn={check.repo_fn!r}"
        return check

    # Compute delta for numeric comparisons
    deck_value = check.deck_value
    delta_pct: float | None = None
    if isinstance(deck_value, (int, float)) and isinstance(check.repo_value, (int, float)):
        delta_pct = _safe_pct(check.repo_value - deck_value, float(deck_value))
    check.delta_pct = delta_pct
    verdict, takeaway = classify(check, check.repo_value, delta_pct)
    if check.verdict is None:
        check.verdict = verdict
    if check.takeaway is None:
        check.takeaway = takeaway
    return check


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--deck",
        choices=("ceba", "july"),
        default="ceba",
        help="Which deck to verify (default: ceba).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Where to write the results JSON (default: <deck_config>.results_json).",
    )
    parser.add_argument(
        "--ids",
        nargs="*",
        default=None,
        help="Optional subset of check ids to run (default: all).",
    )
    args = parser.parse_args(argv)

    config = get_deck(args.deck)
    _Check, CHECKS, _all_rows, KNOWN_GAPS = _load_registry(config)
    out_path = args.out or config.results_json
    extra_runners = _load_july_runners() if config.key == "july" else {}

    targets = [c for c in CHECKS if not args.ids or c.id in args.ids]
    print(
        f"[verify_ceba_dppa_deck] deck={config.key} running {len(targets)} of {len(CHECKS)} checks "
        f"(july_runners={len(extra_runners)})",
        flush=True,
    )

    completed: list[dict] = []
    errs: list[str] = []
    for c in targets:
        before = c.verdict
        c = run_check(c, extra_runners=extra_runners)
        if c.verdict == "err" and before != "err":
            errs.append(c.id)
        completed.append({
            "id": c.id,
            "slide": c.slide,
            "bucket": c.bucket,
            "verdict": c.verdict,
            "delta_pct": c.delta_pct,
        })
        print(f"  {c.id:<48s} slide={c.slide:>2}  verdict={c.verdict}", flush=True)

    payload = {
        "metadata": {
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "deck": str(config.source_pptx.relative_to(REPO_ROOT)).replace("\\", "/"),
            "deck_title": config.deck_title,
            "plan": config.plan_path,
            "registry_size": len(CHECKS),
            "executed": len(targets),
            "errors": errs,
        },
        "summary": {
            "ok": sum(1 for c in completed if c["verdict"] == "ok"),
            "warn": sum(1 for c in completed if c["verdict"] == "warn"),
            "info": sum(1 for c in completed if c["verdict"] == "info"),
            "bad": sum(1 for c in completed if c["verdict"] == "bad"),
            "skip": sum(1 for c in completed if c["verdict"] == "skip"),
            "err": sum(1 for c in completed if c["verdict"] == "err"),
            "calibrated": sum(1 for c in completed if c["verdict"] == "calibrated"),
        },
        "checks": [
            {
                "id": c.id,
                "slide": c.slide,
                "bucket": c.bucket,
                "claim": c.claim,
                "deck_value": c.deck_value,
                "deck_unit": c.deck_unit,
                "deck_citation": c.deck_citation,
                "repo_fn": c.repo_fn,
                "repo_source_ref": c.repo_source_ref,
                "assumptions": c.assumptions,
                "repo_value": c.repo_value,
                "delta_pct": c.delta_pct,
                "verdict": c.verdict,
                "takeaway": c.takeaway,
                "notes": c.notes,
            }
            for c in targets
        ],
        "known_gaps": [
            {
                "id": g.id,
                "slide": g.slide,
                "topic": g.topic,
                "note": g.note,
                "verdict": g.verdict,
            }
            for g in KNOWN_GAPS
        ],
    }

    import os
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload_text = json.dumps(payload, indent=2, default=str)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(payload_text)
        f.flush()
        os.fsync(f.fileno())
    actual_size = out_path.stat().st_size
    s = payload["summary"]
    try:
        rel = out_path.relative_to(REPO_ROOT)
    except ValueError:
        rel = out_path
    print(
        f"[verify_ceba_dppa_deck] wrote {rel} ({actual_size} bytes; cwd={Path.cwd()}) | "
        f"ok={s['ok']} warn={s['warn']} info={s['info']} bad={s['bad']} skip={s['skip']} err={s['err']} calibrated={s['calibrated']}",
        flush=True,
    )
    return 0 if not errs else 2


if __name__ == "__main__":
    sys.exit(main())
