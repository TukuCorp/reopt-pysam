"""A policy data update must not reuse a solve made under the old policy."""

from __future__ import annotations

import json

from reopt_pysam_vn.webapp import service


def _key(folder, monkeypatch, name: str, rate: int) -> str:
    folder.mkdir(exist_ok=True)
    (folder / name).write_text(json.dumps({"rate": rate}), encoding="utf-8")
    manifest = folder / "manifest.json"
    manifest.write_text(json.dumps({"_meta": {}, "tariff": name}), encoding="utf-8")
    monkeypatch.setattr(service, "DEFAULT_MANIFEST", manifest)
    return service.solve_relevant_hash({"case": "saigon18"})


def test_new_policy_version_changes_the_solve_key(tmp_path, monkeypatch):
    assert _key(tmp_path, monkeypatch, "tariff_2025.json", 1) != _key(tmp_path, monkeypatch, "tariff_2026.json", 1)


def test_editing_a_policy_file_changes_the_solve_key(tmp_path, monkeypatch):
    before = _key(tmp_path / "a", monkeypatch, "tariff.json", 1)
    assert _key(tmp_path / "b", monkeypatch, "tariff.json", 1) == before
    assert _key(tmp_path / "a", monkeypatch, "tariff.json", 2) != before
