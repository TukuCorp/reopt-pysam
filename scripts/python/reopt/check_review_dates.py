"""Report policy data in docs/regulatory-watch.md that is due or overdue for review.

CI runs this on every push, where an overdue row only warns, and weekly with
--strict, where it fails. Standard library only, so the job installs nothing.
"""

from __future__ import annotations

import argparse
import datetime
import sys
from pathlib import Path

WATCH_FILE = Path(__file__).resolve().parents[3] / "docs" / "regulatory-watch.md"
NOTICE = datetime.timedelta(days=14)


def review_dates(text: str) -> dict[str, datetime.date]:
    """Return {manifest key: next review date}; raise ValueError when the table cannot be read."""
    rows = [[cell.strip() for cell in line.strip().strip("|").split("|")] for line in text.splitlines() if line.startswith("|")]
    if not rows or "Next review" not in rows[0]:
        raise ValueError("the table has no 'Next review' column")
    column = rows[0].index("Next review")
    dates = {}
    for row in rows[2:]:
        try:
            dates[row[0]] = datetime.date.fromisoformat(row[column])
        except (IndexError, ValueError):
            raise ValueError(f"row '{row[0]}' has no valid review date") from None
    if not dates:
        raise ValueError("the table has no rows")
    return dates


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=WATCH_FILE)
    parser.add_argument("--today", type=datetime.date.fromisoformat, default=datetime.datetime.now(datetime.timezone.utc).date())
    parser.add_argument("--strict", action="store_true", help="exit 1 when a review is overdue")
    args = parser.parse_args()

    try:
        dates = review_dates(args.file.read_text(encoding="utf-8"))
    except ValueError as error:
        print(f"::error::{args.file.name}: {error}")
        return 1
    failed = False
    for key, date in dates.items():
        if date < args.today:
            print(f"::{'error' if args.strict else 'warning'}::{key} policy data is overdue for review since {date}")
            failed = args.strict
        elif date - args.today <= NOTICE:
            print(f"::warning::{key} policy data is due for review on {date}")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
