"""A site far from the bundled solar file must not silently use its sunshine."""

from __future__ import annotations

import pytest
from reopt_pysam_vn.pysam import pvwatts_battery


class _FetchAttempted(Exception):
    pass


def _refuse():
    raise _FetchAttempted


def test_distant_site_does_not_get_the_bundled_file(tmp_path, monkeypatch):
    pytest.importorskip("PySAM")
    monkeypatch.setattr(pvwatts_battery, "_load_nrel_env", _refuse)

    with pytest.raises(_FetchAttempted):
        pvwatts_battery.ensure_solar_resource_file(latitude=10.8, longitude=106.7, cache_dir=tmp_path)


def test_nearby_site_still_gets_the_bundled_file(tmp_path):
    found = pvwatts_battery.ensure_solar_resource_file(latitude=12.5, longitude=109.0, cache_dir=tmp_path)

    assert found == pvwatts_battery.DEFAULT_SOLAR_RESOURCE_FILE
