"""Generate the final closeout HTML report for Ninhsim DPPA Case 2."""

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
    final_summary = _read_json(FINAL)
    decision = final_summary["final_decision"]
    findings = final_summary["critical_findings"]

    chart = chart_card(
        "Case 2 Closeout Timeline",
        "case2FinalChart",
        {
            "type": "bar",
            "data": {
                "labels": [entry["phase"] for entry in final_summary["case_history"]],
                "datasets": [
                    {
                        "label": "Phase count",
                        "data": [1, 1, 1, 1, 1],
                        "backgroundColor": [
                            "#00f5ff",
                            "#39ff14",
                            "#ffd700",
                            "#ff2d78",
                            "#7b61ff",
                        ],
                    }
                ],
            },
            "options": {"responsive": True, "maintainAspectRatio": False},
        },
    )

    sections = {
        "input_output": io_html(
            "This final closeout report packages the full DPPA Case 2 journey into one review artifact so a reader can understand the ending without opening every phase report individually.",
            [
                "Published Phase C through Phase G artifacts and reports.",
                "Final combined decision artifact with explicit reject-or-revise recommendation.",
                "Need for a concise stakeholder-facing closeout view after a multi-phase workflow.",
            ],
            [
                "Published `artifacts/reports/ninhsim/2026-04-15_ninhsim_dppa-case-2_final-summary.json`.",
                f"Published final closeout recommendation `{decision['recommended_position']}` with decision class `{decision['decision_class']}`.",
                "Created one stakeholder-ready final report that points back to the canonical phase artifacts.",
            ],
        ),
        "mermaid": """
flowchart TD
    A[Phase C physical sizing] --> B[Phase D buyer settlement]
    B --> C[Phase E sensitivity screen]
    C --> D[Phase F market replacement and PySAM validation]
    D --> E[Phase G combined decision]
    E --> F[Final closeout report]
""".strip(),
        "tools": render_list(
            [
                "`build_dppa_case_2_final_summary_artifact()` - turns the final decision package into a closeout-ready summary.",
                "Phase reports from C through G - provide the traceable evidence chain behind the final recommendation.",
                "Report skill template - reused for the final stakeholder-facing wrap-up because the workflow spans multiple technical phases.",
            ]
        ),
        "math": math_html(
            [
                "The closeout summary does not introduce new economics; it carries forward the published combined-decision findings and phase history unchanged.",
                f"Final recommendation remains `{decision['recommended_position']}` because buyer premium stays positive at `{findings['buyer_premium_vnd']:.2f} VND` and the developer screen never clears the target hurdle.",
            ]
        ),
        "limits": limits_html(
            [
                "The final report is only as strong as the combined decision artifact beneath it; it improves readability, not underlying evidence quality.",
                "Because the market series is still transferred from another site, the closeout conclusion should be treated as a current best screening answer rather than a final bankability memo.",
            ],
            [
                "A second-best alternative was to skip the final closeout report and stop at the Phase G report.",
                "The separate final report won because the workflow history is long enough that a concise end-state summary adds real review value.",
            ],
        ),
        "errors": errors_html(
            [
                (
                    "WARN",
                    "The closeout recommendation remains contingent on a transferred market series and a simplified PySAM finance screen, so future revival work should change inputs before changing the write-up.",
                )
            ]
        ),
        "charts": charts_html([chart]),
        "open_questions": open_questions_html(
            [
                "Is there enough strategic value in Case 2 to reopen it with new assumptions, or should it remain closed as rejected under the current basis?",
            ],
            [
                "If reopened, start from the combined decision artifact and change one of: market basis, strike basis, DPPA adder, or physical design scope.",
            ],
        ),
    }

    output = write_case_2_report("DPPA Case 2 Final", REPORT_DATE, sections, REPO_ROOT)
    print(f"Report saved -> {output.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
