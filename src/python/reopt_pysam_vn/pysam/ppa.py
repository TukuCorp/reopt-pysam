"""Contract-level helpers for PySAM-backed PPA workflows."""

from __future__ import annotations


def convert_vnd_to_usd(value_vnd: float, exchange_rate_vnd_per_usd: float) -> float:
    """Convert a single VND-denominated price or cost to USD."""

    return float(value_vnd) / float(exchange_rate_vnd_per_usd)
