"""Tests de la TUI: ciclo, alertas, logros, historial y modo demo."""

from __future__ import annotations

import asyncio

from petsec.net import demo as demo_seed
from petsec.net import watch as watch_mod
from petsec.pet.brain import Budget
from petsec.pet.state import PetState
from petsec.ui.app import PetSecApp
from petsec.ui.screens import HelpScreen, HistoryScreen
from petsec.ui.widgets.chat import ChatPanel
from petsec.ui.widgets.pet import PetSprite


class FakeBrain:
    """Cerebro falso: los tests no deben tocar el proxy."""

    def __init__(self) -> None:
        self.budget = Budget()
        self.last_error = None
        self.model = "fake"

    @property
    def available(self) -> bool:
        return True

    @property
    def status(self) -> str:
        return "IA: fake"

    async def explain_events(self, events, context=""):
        return "explicación de prueba"

    async def analyze_cycle(self, diff_text, events, context=""):
        return "análisis del ciclo de prueba"

    async def chat(self, question, context=""):
        return "respuesta de prueba"

    async def stream_chat(self, question, context=""):
        yield "respuesta "
        yield "de prueba"


async def _scan(app) -> None:
    await app._cycle()
    await asyncio.sleep(0)
    await app._cycle()


async def test_demo_cycle_populates_devices_and_alerts() -> None:
    app = PetSecApp(demo=True, brain=FakeBrain())
    async with app.run_test() as pilot:
        await pilot.pause()
        await app._cycle()
        assert len(app.state.devices) == 5
        assert app.state.services
        assert app.state.alerts


async def test_achievements_are_unlocked() -> None:
    app = PetSecApp(demo=True, brain=FakeBrain())
    async with app.run_test() as pilot:
        await pilot.pause()
        await app._cycle()
        # El inventario inicial es info: no cuenta como alerta. La primera alerta
        # real llega con el guion del demo (servicio caído).
        assert "first_alert" not in app.state.achievements
        for _ in range(3):
            app._demo_tick()
        await asyncio.sleep(0.3)
        await pilot.pause()
        assert "first_alert" in app.state.achievements
        assert "new_device" in app.state.achievements


async def test_service_recovery_closes_the_alert() -> None:
    app = PetSecApp(demo=True, brain=FakeBrain())
    async with app.run_test() as pilot:
        await pilot.pause()
        await app._cycle()
        app.state.alerts.append(
            {
                "id": "x",
                "kind": "service_down",
                "host": "192.168.7.20",
                "port": 443,
                "active": True,
                "severity": "critical",
            }
        )
        event = {"kind": "service_up", "host": "192.168.7.20", "port": 443, "severity": "info"}
        await app._apply(
            watch_mod.CycleResult(devices=[], services=[], events=[event], changed=True)
        )
        assert app.state.alerts[-1]["active"] is False


async def test_demo_timeline_fires_scripted_events() -> None:
    app = PetSecApp(demo=True, brain=FakeBrain())
    async with app.run_test() as pilot:
        await pilot.pause()
        await app._cycle()
        for _ in range(3):
            app._demo_tick()
        await asyncio.sleep(0.3)
        await pilot.pause()
        kinds = {a.get("kind") for a in app.state.alerts}
        assert "service_down" in kinds


async def test_history_screen_opens() -> None:
    app = PetSecApp(demo=True, brain=FakeBrain())
    async with app.run_test() as pilot:
        await pilot.pause()
        app.action_history()
        await pilot.pause()
        assert isinstance(app.screen, HistoryScreen)


async def test_status_bar_shows_tokens_and_xp() -> None:
    app = PetSecApp(demo=True, brain=FakeBrain())
    async with app.run_test() as pilot:
        await pilot.pause()
        await app._cycle()
        await pilot.pause()
        assert app.state.xp > 0
        assert app.query_one("#status-bar") is not None


def test_pet_state_defaults_are_sane() -> None:
    state = PetState()
    assert state.level == 1
    assert state.form == "egg"
    assert state.mood == "happy"


def test_demo_seed_has_five_devices() -> None:
    devices, services = demo_seed.fake_network()
    assert len(devices) == 5
    assert any(s["port"] == 445 for s in services)


async def test_layout_gives_room_to_log_and_status() -> None:
    app = PetSecApp(demo=True, brain=FakeBrain())
    async with app.run_test(size=(110, 30)) as pilot:
        await pilot.pause()
        await asyncio.sleep(0.2)
        await pilot.pause()
        log = app.query_one("#log-panel")
        status = app.query_one("#status-panel")
        assert log.size.height >= 4
        assert status.size.height >= 8


async def test_onboarding_appears_on_first_run_and_applies_config() -> None:
    app = PetSecApp(demo=True, brain=FakeBrain())
    async with app.run_test(size=(110, 30)) as pilot:
        await pilot.pause()
        await asyncio.sleep(0.2)
        await pilot.pause()
        app._apply_onboarding(name="Nube", interval=90, ai_enabled=True)
        assert app.state.name == "Nube"
        assert app.state.config["interval"] == 90
        assert app.state.config["onboarded"] is True


async def test_confirm_screen_requires_confirmation_to_clear_alerts() -> None:
    app = PetSecApp(demo=True, brain=FakeBrain())
    async with app.run_test(size=(110, 30)) as pilot:
        await pilot.pause()
        await app._cycle()
        app.state.alerts.append(
            {"id": "1", "kind": "service_down", "host": "h", "port": 1, "active": True}
        )
        app.action_clear_alerts()
        await pilot.pause()
        assert app.state.alerts[-1]["active"] is True
        app._clear_alerts()
        await pilot.pause()
        assert app.state.alerts[-1]["active"] is False


async def test_new_devices_start_unapproved_and_can_be_approved() -> None:
    app = PetSecApp(demo=True, brain=FakeBrain())
    async with app.run_test(size=(110, 30)) as pilot:
        await pilot.pause()
        await app._cycle()
        await pilot.pause()
        pending = app.state.unapproved_devices()
        assert pending
        assert app.state.mood == "worried"
        app._approve_device(pending[0]["ip"])
        await pilot.pause()
        assert pending[0]["ip"] not in [d["ip"] for d in app.state.unapproved_devices()]


async def test_approval_survives_next_cycle() -> None:
    app = PetSecApp(demo=True, brain=FakeBrain())
    async with app.run_test(size=(110, 30)) as pilot:
        await pilot.pause()
        await app._cycle()
        await pilot.pause()
        ip = app.state.devices[0]["ip"]
        app._approve_device(ip)
        await app._cycle()
        await pilot.pause()
        approved = {d["ip"]: d.get("approved") for d in app.state.devices}
        assert approved[ip] is True


async def test_evolution_plays_an_animation_and_settles_on_the_new_form() -> None:
    app = PetSecApp(demo=True, brain=FakeBrain())
    async with app.run_test(size=(110, 30)) as pilot:
        await pilot.pause()
        sprite = app.query_one(PetSprite)
        app.state.form = "cracked_egg"
        app._refresh_ui()
        await pilot.pause()
        assert sprite._anim_frames, "la evolución debería reproducir frames"
        await asyncio.sleep(1.2)
        await pilot.pause()
        assert sprite._anim_frames == []
        assert sprite.form == "cracked_egg"


async def test_inventory_events_are_not_active_alerts() -> None:
    """El primer escaneo es inventario: no debe llenarle la red de alarmas."""
    app = PetSecApp(demo=True, brain=FakeBrain())
    async with app.run_test(size=(110, 30)) as pilot:
        await pilot.pause()
        await app._cycle()
        await pilot.pause()
        active = [a for a in app.state.alerts if a.get("active")]
        assert active == []
        assert app.state.alerts  # el inventario queda en el historial


async def test_chat_panel_is_tall_enough_to_read_answers() -> None:
    app = PetSecApp(demo=True, brain=FakeBrain())
    async with app.run_test(size=(110, 40)) as pilot:
        await pilot.pause()
        await asyncio.sleep(0.2)
        await pilot.pause()
        panel = app.query_one(ChatPanel)
        assert panel.size.height >= 12


async def test_toggle_chat_expands_and_collapses_the_panel() -> None:
    app = PetSecApp(demo=True, brain=FakeBrain())
    async with app.run_test(size=(110, 40)) as pilot:
        await pilot.pause()
        panel = app.query_one(ChatPanel)
        assert not panel.has_class("expanded")
        app.action_toggle_chat()
        await pilot.pause()
        assert panel.has_class("expanded")
        app.action_toggle_chat()
        await pilot.pause()
        assert not panel.has_class("expanded")


async def test_help_screen_lists_the_shortcuts() -> None:
    app = PetSecApp(demo=True, brain=FakeBrain())
    async with app.run_test(size=(110, 40)) as pilot:
        await pilot.pause()
        app.action_help()
        await pilot.pause()
        assert isinstance(app.screen, HelpScreen)


async def test_level_up_is_logged_and_audited() -> None:
    app = PetSecApp(demo=True, brain=FakeBrain())
    messages: list[str] = []
    original = app.log_event

    def spy(message: str, severity: str = "info") -> None:
        messages.append(message)
        original(message, severity)

    app.log_event = spy
    async with app.run_test(size=(110, 30)) as pilot:
        await pilot.pause()
        app.state.xp = 260
        await app._cycle()
        await pilot.pause()
        assert app.state.form == "cracked_egg"
        assert any("EVOLUCIÓN" in message for message in messages)
