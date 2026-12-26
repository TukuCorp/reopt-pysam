"""The two-part tariff study must quote its headline savings at the real pilot charge."""

from __future__ import annotations

import json

from scripts.python.reopt import two_part_tariff_sensitivity as study


def test_headline_uses_the_tariff_files_capacity_charge(tmp_path, monkeypatch):
    solve, out = tmp_path / "solve.json", tmp_path / "out.json"
    solve.write_text(
        json.dumps({
            "ElectricStorage": {"size_kw": 10.0},
            "ElectricLoad": {"load_series_kw": [100.0] * 8760},
            "ElectricUtility": {"electric_to_load_series_kw": [80.0] * 8760},
        }),
        encoding="utf-8",
    )
    tariff = study.REPO_ROOT / "data/vietnam/vn_tariff_2026_decision2892.json"
    charge = json.loads(tariff.read_text(encoding="utf-8-sig"))["data"]["demand_charge"][
        "two_part_tariff_trial"]["capacity_charge_vnd_per_kw_month"][study.DEFAULT_VOLTAGE_LEVEL]
    monkeypatch.setattr("sys.argv", ["study", "--reopt", str(solve), "--output", str(out), "--tariff", str(tariff)])

    study.main()

    assert f'"rate_vnd_per_kw_month": {charge}' in out.read_text(encoding="utf-8")
