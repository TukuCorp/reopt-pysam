"""The Case 3 strike anchor must be the EVN price the factory's own load pays."""

from __future__ import annotations

import pytest
from reopt_pysam_vn.integration.dppa_case_3 import _compute_weighted_evn_from_tou


def test_price_is_weighted_by_load():
    assert _compute_weighted_evn_from_tou([1_000.0, 3_000.0], [1.0, 3.0]) == pytest.approx(2_500.0)


def test_no_load_gives_zero():
    assert _compute_weighted_evn_from_tou([1_000.0], [0.0]) == 0.0
