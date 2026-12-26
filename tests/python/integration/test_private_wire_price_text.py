"""Saigon18 pages must not say a private-wire price is capped.

Decree 243/2026 lets the parties negotiate it; the ceiling limits only surplus sold to EVN.
"""

from __future__ import annotations

from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts" / "python" / "integration"


@pytest.mark.parametrize("name", ["generate_html_report.py", "generate_cross_project_dashboard.py"])
def test_private_wire_price_is_described_as_negotiated(name):
    text = (SCRIPTS / name).read_text(encoding="utf-8")
    capped = ["1,149.86", "1149.86", "ABOVE CEILING", "illegal", "headroom to ceiling", "vs. ceiling"]
    assert [claim for claim in capped if claim in text] == []
    assert "negotiated freely" in text
    assert "surplus sold to EVN" in text
