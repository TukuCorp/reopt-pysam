"""Case 3 must charge EVN peak hours Monday to Saturday."""

from __future__ import annotations

from reopt_pysam_vn.integration import dppa_case_3


def test_saturday_has_peak_hours_and_sunday_does_not():
    rates = dppa_case_3.load_saigon18_tou_series({"assumptions": {}})
    days = [rates[day * 24 : (day + 1) * 24] for day in range(7)]

    assert days[5] == days[0]
    assert max(days[6]) < max(days[0])
