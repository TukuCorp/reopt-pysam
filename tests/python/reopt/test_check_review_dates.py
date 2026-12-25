"""The policy review dates: announced on every push, failed only on the weekly run."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "python" / "reopt" / "check_review_dates.py"
TABLE = """| Manifest key | Active file | Next review |
|---|---|---|
| tariff | a.json | 2027-02-01 |
| emissions | b.json | 2027-06-23 |
"""


def run(tmp_path, *args: str, table: str = TABLE) -> subprocess.CompletedProcess[str]:
    watch = tmp_path / "watch.md"
    watch.write_text(table, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--file", str(watch), *args], capture_output=True, text=True, check=False
    )


@pytest.mark.parametrize(
    ("args", "code", "output"),
    [
        (["--today", "2027-01-17"], 0, ""),
        (["--today", "2027-01-18"], 0, "::warning::tariff policy data is due for review on 2027-02-01\n"),
        (["--today", "2027-02-01", "--strict"], 0, "::warning::tariff policy data is due for review on 2027-02-01\n"),
        (["--today", "2027-02-02"], 0, "::warning::tariff policy data is overdue for review since 2027-02-01\n"),
        (["--today", "2027-02-02", "--strict"], 1, "::error::tariff policy data is overdue for review since 2027-02-01\n"),
    ],
)
def test_push_warns_and_weekly_run_fails(tmp_path, args, code, output):
    result = run(tmp_path, *args)
    assert (result.returncode, result.stdout) == (code, output), result.stderr


@pytest.mark.parametrize(
    "table",
    [
        TABLE.replace("2027-02-01", "soon"),
        TABLE.replace("Next review", "Reviewed"),
        "\n".join(TABLE.splitlines()[:2]),
    ],
    ids=["row without a date", "no date column", "no rows"],
)
def test_an_unreadable_table_always_fails(tmp_path, table):
    result = run(tmp_path, "--today", "2026-12-25", table=table)
    assert result.returncode == 1
    assert "::error::" in result.stdout
