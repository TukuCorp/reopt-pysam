"""Generate the Phase F HTML report for Ninhsim DPPA Case 2."""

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

MARKET = (
    REPO_ROOT
    / "artifacts"
    / "reports"
    / "ninhsim"
    / "2026-04-15_ninhsim_dppa-case-2_market-reference.json"
)
BENCHMARK = (
    REPO_ROOT
    / "artifacts"
    / "reports"
    / "ninhsim"
    / "2026-04-15_ninhsim_dppa-case-2_buyer-benchmark-actual-market.json"
)
PY_SAM = (
    REPO_ROOT
    / "artifacts"
    / "reports"
    / "ninhsim"
    / "2026-04-15_ninhsim_dppa-case-2_pysam-results.json"
)
SCREENING = (
    REPO_ROOT
    / "artifacts"
    / "reports"
    / "ninhsim"
    / "2026-04-15_ninhsim_dppa-case-2_developer-screening.json"
)


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    market = _read_json(MARKET)
    benchmark = _read_json(BENCHMARK)
    pysam = _read_json(PY_SAM)
    screening = _read_json(SCREENING)

    buyer_delta = benchmark["year_one_costs"]["buyer_minus_benchmark_vnd"]
    irr = pysam["outputs"]["project_return_aftertax_irr_fraction"]
    npv = pysam["outputs"]["project_return_aftertax_npv_usd"]
    dscr = pysam["outputs"]["min_dscr"]

    decision_chart = chart_card(
        "Phase F Buyer vs Developer",
        "phaseFDecisionChart",
        {
            "type": "bar",
            "data": {
                "labels": ["Buyer delta kVND", "IRR %", "NPV kUSD", "Min DSCR"],
                "datasets": [
                    {
                        "label": "Value",
                        "data": [
                            buyer_delta / 1000.0,
                            0.0 if irr is None else irr * 100.0,
                            npv / 1000.0,
                            dscr,
                        ],
                        "backgroundColor": ["#00f5ff", "#ff2d78", "#ffd700", "#39ff14"],
                    }
                ],
            },
            "options": {"responsive": True, "maintainAspectRatio": False},
        },
    )
    market_chart = chart_card(
        "Market Reference Sample",
        "phaseFMarketChart",
        {
            "type": "line",
            "data": {
                "labels": ["1", "2", "3", "4", "5", "6"],
                "datasets": [
                    {
                        "label": "Market VND/kWh",
                        "data": market["hourly_series_vnd_per_kwh"][:6],
                        "borderColor": "#00f5ff",
                        "backgroundColor": "#00f5ff",
                        "fill": False,
                    }
                ],
            },
            "options": {"responsive": True, "maintainAspectRatio": False},
        },
    )

    sections = {
        "input_output": io_html(
            "Phase F replaced the retail-scaled market proxy with the best repo-local hourly market series available, reran the buyer settlement against that source, and then executed the Case 2 PySAM developer screen so the current no-overlap story is validated with separate buyer and developer artifacts.",
            [
                "Phase E strike and contract-risk artifacts showing no viable overlap under the proxy market series.",
                "Repo-local Saigon18 extracted hourly CFMP/FMP series as the strongest available local market reference candidate.",
                "Existing Case 2 PySAM bridge and Single Owner runtime from the earlier PySAM phases.",
            ],
            [
                "Published `artifacts/reports/ninhsim/2026-04-15_ninhsim_dppa-case-2_market-reference.json`.",
                "Published actual-market buyer, PySAM, comparison, and screening artifacts for Phase F.",
                f"Final screening now reports `{screening['decision']['recommended_position']}` with combined pass `{screening['decision']['combined_pass']}`.",
            ],
        ),
        "mermaid": """
flowchart TD
    A[Read Phase E outputs and Case 2 physical result] --> B[Load repo-local hourly CFMP series]
    B --> C[Normalize to VND per kWh and rebuild buyer settlement]
    C --> D[Map Case 2 physical result into PySAM Single Owner]
    D --> E{Buyer and developer both pass?}
    E -->|Yes| F[Advance current case]
    E -->|No| G[Reject or revise current case]
    F --> H[Publish comparison and screening artifacts]
    G --> H
""".strip(),
        "tools": render_list(
            [
                "`build_dppa_case_2_market_reference_artifact()` - selects and normalizes the repo-local hourly CFMP/FMP transfer series.",
                "`run_dppa_case_2_buyer_settlement()` - recomputes the buyer view against the replaced hourly market series.",
                "`build_dppa_case_2_single_owner_inputs()` + `run_single_owner_model()` - execute the developer-side PySAM validation on the same Case 2 physical result.",
                "`build_dppa_case_2_reopt_pysam_comparison()` and `build_dppa_case_2_developer_screening()` - keep buyer, developer, and alignment results explicit.",
            ]
        ),
        "math": math_html(
            [
                "Market replacement prefers hourly `CFMP` over `FMP` when both exist, then normalizes VND/MWh-like values to VND/kWh before settlement use.",
                "Buyer pass = savings versus EVN remains positive under the replaced hourly market series; developer pass = after-tax IRR clears the target hurdle.",
                "Phase F decision = advance only if both buyer and developer pass, otherwise classify the current case as revise or reject without blending the metrics.",
            ]
        ),
        "limits": limits_html(
            [
                "The replaced market reference is stronger than the prior proxy but is still transferred from another Vietnam project, so it remains a documented quasi-actual series rather than a site-certified Ninhsim dataset.",
                "PySAM still runs the simplified Single Owner finance stack, so the developer view is a screening result rather than a lender-ready model.",
            ],
            [
                "A second-best alternative was to keep the retail-scaled proxy and run only the PySAM developer check.",
                "The chosen path won because Phase F specifically needed both proxy replacement and developer validation, and the repo already held a better local hourly CFMP source.",
            ],
        ),
        "errors": errors_html(
            [
                (
                    "WARN",
                    "The selected hourly market series is transferred from `saigon18`, not extracted directly for Ninhsim, so Phase F improves credibility but does not fully eliminate market-basis risk.",
                ),
                (
                    "FLAG",
                    "If the current case still fails both buyer and developer screens after market replacement, the likely next move is to revise core assumptions rather than continue widening the same strike band.",
                ),
            ]
        ),
        "charts": charts_html([decision_chart, market_chart]),
        "open_questions": open_questions_html(
            [
                "Can a true Ninhsim-specific hourly CFMP/FMP dataset be sourced to replace the transferred Saigon18 market series?",
                "Should the next screening gate require non-negative NPV or minimum DSCR in addition to the IRR hurdle?",
            ],
            [
                "Move into Phase G with the new buyer, market, PySAM, and comparison artifacts consolidated into one final decision package.",
                "If the case remains non-viable, use Phase G to document whether the right action is reject, revise strike, or revisit physical design assumptions.",
            ],
        ),
    }

    output = write_case_2_report("DPPA Case 2 Phase F", REPORT_DATE, sections, REPO_ROOT)
    print(f"Report saved -> {output.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
