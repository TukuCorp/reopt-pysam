"""HTML blocks the phase-report emitters under ``scripts/python/integration/`` share.

``common/reporting.py`` owns the page; this module owns the pieces that go into it.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from reopt_pysam_vn.common.reporting import phase_report_template


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def render_list(items: list[str]) -> str:
    return "<ul>" + "".join(f"<li>{item}</li>" for item in items) + "</ul>"


def render_column(label: str, items: list[str]) -> str:
    return (
        '<div class="column-card">'
        f'<h3 class="column-label">{label}</h3>'
        '<div class="splitter"></div>'
        f"{render_list(items)}"
        "</div>"
    )


def render_tools_table(rows: list[tuple[str, str, str]]) -> str:
    body = "".join(
        f"<tr><td><code>{tool}</code></td><td>{purpose}</td><td>{outcome}</td></tr>"
        for tool, purpose, outcome in rows
    )
    return (
        "<table><thead><tr><th>Tool / Method</th><th>Purpose</th><th>Outcome</th></tr></thead>"
        f"<tbody>{body}</tbody></table>"
    )


def render_chart_block(
    canvas_id: str, chart_type: str, data: dict, options: dict, height_px: int = 320
) -> str:
    chart_json = json.dumps({"type": chart_type, "data": data, "options": options}, ensure_ascii=True)
    return (
        f'<div style="position: relative; height: {height_px}px; margin-bottom: 24px;">'
        f'<canvas id="{canvas_id}"></canvas>'
        "</div>"
        "<script>"
        f"new Chart(document.getElementById('{canvas_id}'), {chart_json});"
        "</script>"
    )


# --- Ninhsim DPPA Case 2 layout ------------------------------------------------


def _two_columns(kind: str, columns: list[tuple[str, str, list[str]]]) -> str:
    body = "".join(
        f'<div class="{kind}-col {kind}-col--{modifier}">'
        f'<div class="{kind}-col-label">{label}</div>'
        f"{render_list(items)}"
        "</div>"
        for modifier, label, items in columns
    )
    return f'<div class="{kind}-grid">{body}</div>'


def io_html(narrative: str, inputs: list[str], outputs: list[str]) -> str:
    return f'<p class="narrative">{narrative}</p>' + _two_columns(
        "io", [("in", "Inputs", inputs), ("out", "Outputs", outputs)]
    )


def math_html(items: list[str]) -> str:
    return '<div class="math-content">' + render_list(items) + "</div>"


def limits_html(limitations: list[str], alternative: list[str]) -> str:
    return _two_columns(
        "limits",
        [("current", "Limitations", limitations), ("alt", "2nd-Best Alternative", alternative)],
    )


def open_questions_html(questions: list[str], next_steps: list[str]) -> str:
    return _two_columns(
        "questions",
        [("questions", "Open Questions", questions), ("next", "Next Phase Seeds", next_steps)],
    )


def errors_html(entries: list[tuple[str, str]]) -> str:
    if not entries:
        return '<div class="no-data">Phase completed without errors, warnings, or flags.</div>'
    items = "".join(
        "<li>"
        f'<span class="badge badge--{severity.lower()}">[{severity}]</span>'
        f"<span>{text}</span>"
        "</li>"
        for severity, text in entries
    )
    return f'<ul class="errors-list">{items}</ul>'


def charts_html(charts: list[str]) -> str:
    return '<div class="charts-grid">' + "".join(charts) + "</div>"


def chart_card(title: str, canvas_id: str, chart_config: dict) -> str:
    return (
        '<div class="chart-card">'
        f'<div class="chart-card-title">{title}</div>'
        '<div class="chart-wrap">'
        f'<canvas id="{canvas_id}"></canvas>'
        "</div>"
        "<script>"
        f"new Chart(document.getElementById('{canvas_id}'), {json.dumps(chart_config, ensure_ascii=True)});"
        "</script>"
        "</div>"
    )


def write_case_2_report(phase_name: str, report_date: str, sections: dict[str, str], repo_root: Path) -> Path:
    """Fill the phase template from Case 2's section keys and write it under ``reports/``."""
    html = phase_report_template().read_text(encoding="utf-8")
    for token, value in {
        "{{PHASE_NAME}}": phase_name,
        "{{DATE}}": report_date,
        "{{PROJECT}}": repo_root.name,
        "{{REPO}}": str(repo_root),
        "{{INPUT_OUTPUT_CONTENT}}": sections["input_output"],
        "{{MERMAID_DIAGRAM}}": sections["mermaid"],
        "{{TOOLS_METHODS}}": sections["tools"],
        "{{MATH_ALGORITHM}}": sections["math"],
        "{{LIMITATIONS_ALTERNATIVE}}": sections["limits"],
        "{{ERRORS_WARNINGS}}": sections["errors"],
        "{{CHARTS_SECTION}}": sections["charts"],
        "{{OPEN_QUESTIONS}}": sections["open_questions"],
    }.items():
        html = html.replace(token, value)
    output_path = repo_root / "reports" / f"{report_date}-{slugify(phase_name)}.html"
    output_path.write_text(html, encoding="utf-8")
    return output_path
