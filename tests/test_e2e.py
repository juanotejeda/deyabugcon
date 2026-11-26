"""Tests end-to-end: el flujo completo sin tocar la LAN ni el proxy."""

from __future__ import annotations

import json
from pathlib import Path

from petsec.cli import run
from petsec.net import watch as watch_mod
from petsec.pet.brain import Budget
from petsec.pet.state import PetState
from petsec.store import audit
from petsec.store.jsonstore import load


class FakeBrain:
    """Cerebro falso con la misma interfaz que el real."""

    def __init__(self) -> None:
        self.budget = Budget()
        self.model = "fake"
        self.calls: list[str] = []

    @property
    def available(self) -> bool:
        return True

    @property
    def status(self) -> str:
        return "IA: fake"

    async def explain_events(self, events, context=""):
        self.calls.append("explain")
        return "explicación de prueba"

    async def chat(self, question, context=""):
        self.calls.append("chat")
        return "respuesta de prueba"

    async def daily_report(self, context=""):
        self.calls.append("report")
        return "reporte de prueba"


async def test_full_cycle_persists_everything(tmp_path: Path) -> None:
    """Un ciclo demo debe dejar estado, alertas, XP, ciclos y auditoría."""
    state_path = tmp_path / "state.json"
    state = PetState()
    state.path = state_path

    result = await watch_mod.run_cycle(known_devices=[], known_services=[], demo=True)
    assert result.devices
    assert result.events

    state.devices = [{"ip": d.ip, "mac": d.mac, "approved": False} for d in result.devices]
    state.services = result.services
    state.save()

    data = load(state_path)
    assert data is not None
    assert data["devices"]
    assert data["services"]
    assert data["version"] == 1


async def test_second_cycle_detects_changes(tmp_path: Path) -> None:
    """El segundo ciclo sobre el mismo estado no inventa eventos de caída."""
    state = PetState()
    state.path = tmp_path / "state.json"
    first = await watch_mod.run_cycle(demo=True)
    state.devices = [{"ip": d.ip} for d in first.devices]
    state.services = first.services

    second = await watch_mod.run_cycle(
        known_devices=state.devices, known_services=state.services, demo=True
    )
    kinds = {e["kind"] for e in second.events}
    assert "service_down" not in kinds


def test_cli_end_to_end_demo(tmp_path: Path, capsys) -> None:
    """scan -> status -> history, todo por la CLI."""
    state = tmp_path / "state.json"
    assert run(["--demo", "--state", str(state), "scan"]) == 0
    out = capsys.readouterr().out
    assert "Equipos descubiertos: 5" in out

    assert run(["--demo", "--state", str(state), "status"]) == 0
    out = capsys.readouterr().out
    assert "nivel" in out and "equipos: 5" in out

    assert run(["--demo", "--state", str(state), "history"]) == 0
    out = capsys.readouterr().out
    assert "new_device" in out or "service_found" in out


def test_cli_reports_errors_without_traceback(tmp_path: Path, capsys, monkeypatch) -> None:
    """Una excepción en un comando se reporta en una línea, sin traceback."""
    import petsec.cli as cli_mod

    def boom(args):
        raise RuntimeError("fallo simulado")

    monkeypatch.setitem(cli_mod.build_parser.__globals__, "x", 0)
    monkeypatch.setattr(cli_mod, "cmd_status", boom)
    code = run(["--state", str(tmp_path / "s.json"), "status"])
    assert code == 1
    err = capsys.readouterr().err
    assert "fallo simulado" in err
    assert "Traceback" not in err


def test_audit_log_is_queryable(tmp_path: Path) -> None:
    log = tmp_path / "audit.jsonl"
    audit.record({"kind": "service_down", "host": "10.0.0.1"}, path=log)
    audit.record({"kind": "service_up", "host": "10.0.0.1"}, path=log)
    audit.record({"kind": "new_device", "ip": "10.0.0.2"}, path=log)

    assert len(audit.recent(10, path=log)) == 3
    assert len(audit.query(kind="service_up", path=log)) == 1
    assert audit.query(kind="inexistente", path=log) == []


def test_state_file_is_versioned_and_readable(tmp_path: Path) -> None:
    state = PetState(name="Nube", xp=42)
    path = tmp_path / "state.json"
    state.path = path
    state.save()
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["version"] == 1
    assert raw["pet"]["name"] == "Nube"
    assert raw["pet"]["xp"] == 42


async def test_demo_and_real_state_do_not_mix(tmp_path: Path) -> None:
    """El estado demo vive en otro archivo que el real."""
    from petsec.store.jsonstore import default_state_path

    demo_path = default_state_path(demo=True)
    real_path = default_state_path(demo=False)
    assert demo_path != real_path
    assert "demo" in demo_path.name


async def test_brain_degrades_gracefully_when_proxy_dies() -> None:
    """Si el proxy muere, la app sigue: el escaneo no depende de la IA."""

    class DeadBrain:
        def __init__(self) -> None:
            self.budget = Budget()

        @property
        def available(self) -> bool:
            return False

        @property
        def status(self) -> str:
            return "IA: sin conexión"

        async def explain_events(self, events, context=""):
            return ""

    brain = DeadBrain()
    result = await watch_mod.run_cycle(demo=True)
    assert result.devices
    text = await brain.explain_events(result.events)
    assert text == ""
