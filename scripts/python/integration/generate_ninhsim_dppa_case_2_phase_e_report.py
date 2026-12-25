"""Generate the Phase E HTML report for Ninhsim DPPA Case 2."""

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

STRIKE = (
    REPO_ROOT
    / "artifacts"
    / "reports"
    / "ninhsim"
    / "2026-04-15_ninhsim_dppa-case-2_strike-sensitivity.json"
)
RISK = (
    REPO_ROOT
    / "artifacts"
    / "reports"
    / "ninhsim"
    / "2026-04-15_ninhsim_dppa-case-2_contract-risk.json"
)


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    strike = _read_json(STRIKE)
    risk = _read_json(RISK)

    strike_results = strike["strike_sweep_results"]
    adder_results = risk["adder_sensitivity"]["results"]
    overlap_found = strike["negotiation_summary"]["overlap_found"]
    recommended = strike["negotiation_summary"]["recommended_position"]

    strike_chart = chart_card(
        "Strike Sweep Buyer vs Developer",
        "phaseEStrikeChart",
        {
            "type": "bar",
            "data": {
                "labels": [
                    f"{entry['strike_price_vnd_per_kwh']:.0f}"
                    for entry in strike_results
                ],
                "datasets": [
                    {
                        "label": "Buyer delta vs EVN (kVND)",
                        "data": [
                            entry["buyer_minus_benchmark_vnd"] / 1000.0
                            for entry in strike_results
                        ],
                        "backgroundColor": "#00f5ff",
                    },
                    {
                        "label": "Developer IRR %",
                        "data": [
                            0.0
                            if entry["developer_irr_fraction"] is None
                            else entry["developer_irr_fraction"] * 100.0
                            for entry in strike_results
                        ],
                        "backgroundColor": "#ff2d78",
                    },
                ],
            },
            "options": {
                "responsive": True,
                "maintainAspectRatio": False,
            },
        },
    )
    risk_chart = chart_card(
        "Adder Sensitivity Customer Delta",
        "phaseERiskChart",
        {
            "type": "line",
            "data": {
                "labels": [
                    f"{entry['dppa_adder_vnd_per_kwh']:.0f}" for entry in adder_results
                ],
                "datasets": [
                    {
                        "label": "Buyer delta vs EVN (kVND)",
                        "data": [
                            entry["buyer_minus_benchmark_vnd"] / 1000.0
                            for entry in adder_results
                        ],
                        "borderColor": "#ffd700",
                        "backgroundColor": "#ffd700",
                        "fill": False,
                    }
                ],
            },
            "options": {
                "responsive": True,
                "maintainAspectRatio": False,
            },
        },
    )

    sections = {
        "input_output": io_html(
            "Phase E turned the frozen Phase D buyer ledger into an executable negotiation screen by sweeping strike and contract-rule variants, then comparing buyer acceptability against developer finance viability without collapsing the two views into one blended metric.",
            [
                "Solved Phase C physical summary and Phase D buyer settlement baseline.",
                "Existing PySAM Single Owner bridge so the developer screen reuses repo finance logic.",
                "User request to implement Phase E and publish the synchronized report artifact on completion.",
            ],
            [
                "Published `artifacts/reports/ninhsim/2026-04-15_ninhsim_dppa-case-2_strike-sensitivity.json`.",
                "Published `artifacts/reports/ninhsim/2026-04-15_ninhsim_dppa-case-2_contract-risk.json`.",
                f"Negotiation summary now reports overlap `{overlap_found}` with recommended position `{recommended}`.",
            ],
        ),
        "mermaid": """
flowchart TD
    A[Load Phase D settlement baseline] --> B[Build PySAM developer inputs from Case 2 physical outputs]
    B --> C[Sweep strike candidates and re-run buyer ledger]
    C --> D{Buyer and developer both pass?}
    D -->|Yes| E[Record overlap candidates]
    D -->|No| F[Record buyer-only or developer-only candidates]
    F --> G[Sweep adder KPP and excess-treatment stress cases]
    E --> G
    G --> H[Publish Phase E JSON artifacts and HTML report]
""".strip(),
        "tools": render_list(
            [
                "`build_dppa_case_2_strike_sensitivity()` - replays the buyer ledger across strike variants and optional PySAM developer checks.",
                "`build_dppa_case_2_contract_risk_sensitivity()` - stresses DPPA adder, KPP, and excess-generation treatment without changing the physical solve.",
                "`build_dppa_case_2_single_owner_inputs()` - maps the Case 2 physical output into the existing Single Owner finance runtime.",
                "Report skill template - reused the repo-standard 9-section self-contained HTML structure.",
            ]
        ),
        "math": math_html(
            [
                "Strike sweep anchor = weighted EVN tariff x (1 - strike discount fraction), evaluated against the frozen Phase D buyer ledger and the existing developer IRR threshold.",
                "Buyer pass = negative or zero `buyer_minus_benchmark_vnd`; developer pass = after-tax IRR greater than or equal to the target IRR fraction.",
                "Contract-risk sweeps keep physical quantities fixed and vary only DPPA adder, KPP factor, and whether excess renewable generation creates extra CfD exposure.",
            ]
        ),
        "limits": limits_html(
            [
                "The developer overlap still inherits PySAM Single Owner simplifications, so Phase E is a screening surface rather than a full negotiated contract model.",
                "Strike overlap conclusions remain sensitive to the proxy market-price series until a trusted hourly CFMP/FMP dataset replaces it.",
            ],
            [
                "A second-best alternative was to run buyer-only strike sweeps and postpone the developer side to Phase F.",
                "The chosen path won because the user asked for Phase E execution now, and the repo already had enough bridge infrastructure to expose buyer-versus-developer mismatch explicitly.",
            ],
        ),
        "errors": errors_html(
            [
                (
                    "WARN",
                    "Phase E still relies on the proxy market-price path inherited from Phase D, so the overlap screen should be treated as directional until the market series is upgraded.",
                ),
                (
                    "FLAG",
                    "The current base case may produce no buyer/developer overlap, which is a useful commercial result but not yet a financeable recommendation.",
                ),
            ]
        ),
        "charts": charts_html([strike_chart, risk_chart]),
        "open_questions": open_questions_html(
            [
                "Which actual hourly CFMP/FMP series should replace the provisional proxy before the negotiation screen is treated as bankable?",
                "Should later phases add a second developer hurdle such as non-negative NPV or minimum DSCR on top of IRR?",
            ],
            [
                "Use the Phase E outputs to decide whether Phase F should validate only overlap candidates or also document no-overlap scenarios explicitly in PySAM.",
                "Add the final combined decision artifact in Phase G so buyer, developer, and contract-risk conclusions are reviewed in one place.",
            ],
        ),
    }

    output = write_case_2_report("DPPA Case 2 Phase E", REPORT_DATE, sections, REPO_ROOT)
    print(f"Report saved -> {output.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
