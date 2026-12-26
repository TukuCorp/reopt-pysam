"""Case 3 must charge peak rates for five hours a day, as the source workbook states."""

from __future__ import annotations

from reopt_pysam_vn.integration import dppa_case_3


def test_a_weekday_has_the_five_peak_hours_of_the_old_schedule():
    monday = dppa_case_3.load_saigon18_tou_series({"assumptions": {}})[:24]

    # 09:30-11:30 is billed as hours 9 and 10, 17:00-20:00 as hours 17 to 19.
    assert [h for h, rate in enumerate(monday) if rate == max(monday)] == [9, 10, 17, 18, 19]
    assert [h for h, rate in enumerate(monday) if rate == min(monday)] == [0, 1, 2, 3, 22, 23]
