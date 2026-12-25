"""Generate the Phase G HTML report for Ninhsim DPPA Case 2."""

from __future__ import annotations

import json
from pathlib import Path

from reopt_pysam_vn.common.report_blocks import (
    chart_card,
    charts_html,
    errors_html,
    io_html,
    limits_html,
    math_html,
    open_questions_html,
    render_list,
    write_case_2_report,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
REPORT_DATE = "2026-04-15"
OUTPUT_DIR = REPO_ROOT / "reports"

COMBINED = (
    REPO_ROOT
    / "artifacts"
    / "reports"
    / "ninhsim"
    / "2026-04-15_ninhsim_dppa-case-2_combined-decision.json"
)
FINAL = (
    REPO_ROOT
    / "artifacts"
    / "reports"
    / "ninhsim"
    / "2026-04-15_ninhsim_dppa-case-2_final-summary.json"
)


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    combined = _read_json(COMBINED)
    _final_summary = _read_json(FINAL)

    decision = combined["decision"]
    findings = combined["critical_findings"]
    chart = chart_card(
        "Phase G Critical Findings",
        "phaseGDecisionChart",
        {
            "type": "bar",
            "data": {
                "labels": [
                    "Buyer premium kVND",
                    "Best dev NPV kUSD",
                    "Excess stress kVND",
                ],
                "datasets": [
                    {
                        "label": "Value",
                        "data": [
                            findings["buyer_premium_vnd"] / 1000.0,
                            findings["best_tested_developer_npv_usd"] / 1000.0,
                            findings["excess_cfd_stress_vnd"] / 1000.0,
                        ],
                        "backgroundColor": ["#ff2d78", "#ffd700", "#00f5ff"],
                    }
                ],
            },
            "options": {"responsive": True, "maintainAspectRatio": False},
        },
    )

    sections = {
        "input_output": io_html(
            "Phase G assembled the published Phase C-F artifacts into one explicit Case 2 decision package, then added a final closeout summary because the workflow now spans multiple phases and ends with a clear reject-or-revise recommendation.",
            [
                "Published Phase C physical summary, Phase E sensitivities, and Phase F developer screening artifacts.",
                "Existing combined-decision and final-report patterns from earlier Ninhsim workflows.",
                "Requirement to make the final recommendation explicit instead of leaving it spread across separate phase outputs.",
            ],
            [
                "Published `artifacts/reports/ninhsim/2026-04-15_ninhsim_dppa-case-2_combined-decision.json`.",
                "Published `artifacts/reports/ninhsim/2026-04-15_ninhsim_dppa-case-2_final-summary.json`.",
                f"Phase G now records the final decision as `{decision['recommended_position']}` with decision class `{decision['decision_class']}`.",
            ],
        ),
        "mermaid": """
flowchart TD
    A[Read published Phase C-F artifacts] --> B[Assemble physical buyer contract-risk and developer views]
    B --> C[Compute critical findings and market-quality classification]
    C --> D{Advance revise or reject?}
    D -->|Reject| E[Publish combined decision artifact]
    D -->|Revise| E
    D -->|Advance| E
    E --> F[Publish final closeout summary and reports]
""".strip(),
        "tools": render_list(
            [
                "`build_dppa_case_2_combined_decision_artifact()` - consolidates the Phase C-F outputs into one machine-readable recommendation surface.",
                "`build_dppa_case_2_final_summary_artifact()` - creates a closeout artifact that captures the full Case 2 phase history and final recommendation.",
                "`scripts/python/integration/analyze_ninhsim_dppa_case_2_phase_g.py` - regenerates the final decision package from canonical artifact paths.",
                "Report skill template - reused for both the implementation-phase report and the optional final closeout report because the workflow now justifies both.",
            ]
        ),
        "math": math_html(
            [
                "Decision class is derived from the published screening recommendation: `advance*` -> advance, `reject*` -> reject, and everything else -> revise.",
                "Critical finding rollup keeps the highest-value contract-risk and commercial stressors visible: buyer premium, best tested developer NPV, and excess-generation CfD stress.",
                "Market-reference quality is downgraded to `transferred_repo_local` when the selected series comes from another case rather than a site-specific Ninhsim dataset.",
            ]
        ),
        "limits": limits_html(
            [
                "Phase G does not improve the underlying economics; it only makes the existing Phase C-F conclusions explicit and reviewable in one place.",
                "The final package still inherits the transferred-market-series limitation from Phase F and the simplified Single Owner finance screen.",
            ],
            [
                "A second-best alternative was to stop at the Phase F report and let reviewers infer the overall outcome from separate artifacts.",
                "The chosen path won because the user asked for Phase G, and the repo plan explicitly called for one combined decision package plus final reporting when warranted.",
            ],
        ),
        "errors": errors_html(
            [
                (
                    "WARN",
                    "The final recommendation remains constrained by the transferred `saigon18` market series and should not be interpreted as a site-certified bankability result.",
                ),
                (
                    "FLAG",
                    "Phase G confirms a reject-or-revise outcome rather than uncovering a hidden viable band, so further work should change assumptions instead of only repackaging the same case again.",
                ),
            ]
        ),
        "charts": charts_html([chart]),
        "open_questions": open_questions_html(
            [
                "Can a true Ninhsim hourly CFMP/FMP series be sourced before any future Case 2 revival?",
                "If the case is revised, should the first knob be strike basis, DPPA adder, or physical design scope?",
            ],
            [
                "Use the new final summary to brief stakeholders on whether Case 2 should be rejected outright or reopened only with materially different assumptions.",
                "If a future restart happens, begin from the combined decision artifact instead of replaying the full Phase C-F history from scratch.",
            ],
        ),
    }

    output = write_case_2_report("DPPA Case 2 Phase G", REPORT_DATE, sections, REPO_ROOT)
    print(f"Report saved -> {output.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
