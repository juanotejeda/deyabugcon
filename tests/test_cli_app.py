"""Tests de la CLI y de la TUI (con Pilot)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from petsec.cli import run
from petsec.ui.app import PetSecApp


def test_cli_version(capsys) -> None:
    with __import__("pytest").raises(SystemExit) as exc:
        run(["--version"])
    assert exc.value.code == 0


def test_cli_scan_in_demo_mode(tmp_path: Path, capsys) -> None:
    state = tmp_path / "state.json"
    assert run(["--demo", "--state", str(state), "scan"]) == 0
    out = capsys.readouterr().out
    assert "Vecinos descubiertos" in out
    assert json.loads(state.read_text(encoding="utf-8"))["devices"]


def test_cli_status(tmp_path: Path, capsys) -> None:
    state = tmp_path / "state.json"
    run(["--demo", "--state", str(state), "scan"])
    capsys.readouterr()
    assert run(["--state", str(state), "status"]) == 0
    out = capsys.readouterr().out
    assert "nivel" in out
    assert "tokens" in out


def test_cli_config_prints_json(tmp_path: Path, capsys) -> None:
    assert run(["--state", str(tmp_path / "s.json"), "config"]) == 0
    config = json.loads(capsys.readouterr().out)
    assert config["ai_model"] == "retoia-auto"


async def test_app_mounts_panels(tmp_path: Path) -> None:
    tmp_path / "state.json"
    app = PetSecApp(demo=True)
    async with app.run_test() as pilot:
        await pilot.pause()
        assert app.query_one("#pet-panel")
        assert app.query_one("#log-panel")
        assert app.query_one("#status-panel")
        assert app.query_one("#chat-input")


async def test_app_scan_updates_state(tmp_path: Path) -> None:
    app = PetSecApp(demo=True)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("s")
        await asyncio.sleep(0.5)
        await pilot.pause()
        assert len(app.state.devices) == 5
        assert app.state.xp > 0


async def test_app_pause_toggles() -> None:
    app = PetSecApp(demo=True)
    async with app.run_test() as pilot:
        await pilot.pause()
        app.action_pause()
        assert app.paused is True
        app.action_pause()
        assert app.paused is False
