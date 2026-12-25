"""Load synthesis must call the current NREL API address."""

from __future__ import annotations

import io

from reopt_pysam_vn.ingestion import synthesize
from reopt_pysam_vn.reopt.preprocess import REOPT_API_BASE_URL


def test_simulated_load_uses_the_shared_api_address(monkeypatch):
    called = []

    def fake_urlopen(request, timeout):
        called.append(request.full_url)
        return io.BytesIO(b'{"loads_kw": [1.0]}')

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    synthesize._call_simulated_load_api(1.0, 10.8, 106.7, "Warehouse", "test")

    assert called[0].startswith(f"{REOPT_API_BASE_URL}/simulated_load/")
