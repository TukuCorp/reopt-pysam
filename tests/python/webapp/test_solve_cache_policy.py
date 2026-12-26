"""A policy data update must not reuse a solve made under the old policy."""

from __future__ import annotations

import json

from reopt_pysam_vn.webapp import service


def test_new_policy_version_changes_the_solve_key(tmp_path, monkeypatch):
    keys = []
    for version in ("2025", "2026"):
        manifest = tmp_path / f"{version}.json"
        manifest.write_text(json.dumps({"tariff": f"vn_tariff_{version}.json"}), encoding="utf-8")
        monkeypatch.setattr(service, "DEFAULT_MANIFEST", manifest, raising=False)
        keys.append(service.solve_relevant_hash({"case": "saigon18"}))

    assert keys[0] != keys[1]
