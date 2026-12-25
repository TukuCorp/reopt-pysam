"""The shared report blocks, checked through the pages they end up in."""

from __future__ import annotations

import re

import pytest
from reopt_pysam_vn.common import report_blocks as blocks
from reopt_pysam_vn.common.reporting import write_report

CHART = {"type": "bar", "data": {"labels": ["Đêm"], "datasets": []}, "options": {}}


@pytest.fixture
def case_2_page(tmp_path):
    (tmp_path / "reports").mkdir()
    sections = {
        "input_output": blocks.io_html("Why this phase ran.", ["load"], ["settlement"]),
        "mermaid": "flowchart LR\n  A --> B",
        "math": blocks.math_html(["strike = 0.95 x EVN"]),
        "tools": blocks.render_tools_table([("pytest", "check", "green")]),
        "charts": blocks.charts_html([blocks.chart_card("Cost gap", "gap", CHART)]),
        "limits": blocks.limits_html(["one year only"], ["private wire"]),
        "errors": blocks.errors_html([("WARNING", "proxy market price")]),
        "open_questions": blocks.open_questions_html(["who bears losses?"], ["Phase H"]),
    }
    path = blocks.write_case_2_report("DPPA Case 2 Phase F (FMP)", "2026-04-15", sections, tmp_path)
    return path, path.read_text(encoding="utf-8")


def test_case_2_page_lands_under_reports_with_a_slug_name(case_2_page, tmp_path):
    path, _ = case_2_page
    assert path == tmp_path / "reports" / "2026-04-15-dppa-case-2-phase-f-fmp.html"


def test_case_2_page_shows_every_section_and_no_raw_token(case_2_page):
    _, html = case_2_page
    for text in (
        "Why this phase ran.",
        "strike = 0.95 x EVN",
        "<td><code>pytest</code></td><td>check</td><td>green</td>",
        '<div class="chart-card-title">Cost gap</div>',
        "private wire",
        '<span class="badge badge--warning">[WARNING]</span><span>proxy market price</span>',
        "who bears losses?",
    ):
        assert text in html
    assert re.findall(r"\{\{[A-Z_]+\}\}", html) == []


def test_clean_phase_says_so():
    assert "without errors, warnings, or flags" in blocks.errors_html([])


def test_column_and_chart_blocks_render_into_a_phase_page(tmp_path):
    path = write_report(
        tmp_path / "phase.html",
        {
            "PHASE_NAME": "Ninhsim phase 12",
            "INPUT_OUTPUT_CONTENT": blocks.render_column("Inputs", ["8760 load", "tariff"]),
            "CHARTS_SECTION": blocks.render_chart_block("npv", "bar", CHART["data"], {}, height_px=280),
        },
    )
    html = path.read_text(encoding="utf-8")
    assert '<h3 class="column-label">Inputs</h3><div class="splitter"></div><ul><li>8760 load</li><li>tariff</li></ul>' in html
    assert 'height: 280px; margin-bottom: 24px;"><canvas id="npv"></canvas>' in html
    # non-ASCII labels are escaped, so the script survives any page encoding
    assert "\\u0110\\u00eam" in html
