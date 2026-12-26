"""The cross-project dashboard's $/kW figures must be per kW."""

from __future__ import annotations

from scripts.python.integration import generate_cross_project_dashboard as dashboard


def test_capex_is_per_kw():
    assert dashboard.capex_per_kw(50_000_000.0, 50.0) == 1_000.0
