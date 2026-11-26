"""Tests del store JSON atómico y versionado."""

from __future__ import annotations

import json
from pathlib import Path

from petsec.store.jsonstore import CURRENT_VERSION, load, migrate, save


def test_save_and_load_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "state.json"
    save(path, {"pet": {"name": "PetSec"}})
    data = load(path)
    assert data is not None
    assert data["pet"]["name"] == "PetSec"
    assert data["version"] == CURRENT_VERSION


def test_save_is_atomic_and_leaves_no_temp_files(tmp_path: Path) -> None:
    path = tmp_path / "state.json"
    save(path, {"pet": {}})
    leftovers = [p.name for p in tmp_path.iterdir() if p.name != "state.json"]
    assert leftovers == []


def test_load_returns_none_for_corrupted_file(tmp_path: Path) -> None:
    path = tmp_path / "state.json"
    path.write_text("{no es json", encoding="utf-8")
    assert load(path) is None


def test_load_returns_none_for_missing_file(tmp_path: Path) -> None:
    assert load(tmp_path / "nope.json") is None


def test_migrate_fills_defaults() -> None:
    data = migrate({"version": 99})
    for key in ("pet", "devices", "services", "alerts", "achievements", "spend", "config"):
        assert key in data
    assert data["version"] == CURRENT_VERSION


def test_save_writes_valid_json(tmp_path: Path) -> None:
    path = tmp_path / "state.json"
    save(path, {"alerts": [{"kind": "service_down"}]})
    assert json.loads(path.read_text(encoding="utf-8"))["alerts"][0]["kind"] == "service_down"
