"""The Case 3 final report must show the developer's yearly energy in million kWh."""

from __future__ import annotations

import json
import runpy
from collections import defaultdict
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "scripts/python/integration/generate_dppa_case_3_final_report.py"


def test_year_one_energy_is_in_million_kwh(monkeypatch):
    real_read = Path.read_text

    def read_text(self, *args, **kwargs):
        return "{}" if self.name.endswith(".json") else real_read(self, *args, **kwargs)

    def loads(_):
        return defaultdict(lambda: defaultdict(float), inputs={"matched_kwh": 5_224_320.0})

    monkeypatch.setattr(Path, "read_text", read_text)
    monkeypatch.setattr(json, "loads", loads)

    text = runpy.run_path(str(SCRIPT))["phase_analysis"]

    assert "5.22M kWh" in text
