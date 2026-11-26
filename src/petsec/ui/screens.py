"""Pantallas modales de PetSec: onboarding, historial y confirmaciones."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, RichLog, Static

from petsec.store import audit


class HistoryScreen(ModalScreen):
    """Historial completo de eventos registrados."""

    BINDINGS = [("escape", "dismiss", "Cerrar")]

    def compose(self) -> ComposeResult:
        with Vertical(id="history-dialog"):
            yield Static("Historial de eventos")
            yield RichLog(id="history-log")

    def on_mount(self) -> None:
        log = self.query_one("#history-log", RichLog)
        events = audit.recent(200)
        if not events:
            log.write("Todavía no hay eventos registrados.")
            return
        for event in events:
            log.write(f"[#94a3b8]{event.get('at', 0):.0f}[/] [{event.get('kind')}] {event}")


class ConfirmScreen(ModalScreen):
    """Confirmación para acciones con efecto sobre el estado."""

    BINDINGS = [Binding("escape", "dismiss", "Cancelar", show=True)]

    def __init__(self, question: str, on_confirm=None) -> None:
        super().__init__()
        self.question = question
        self.on_confirm = on_confirm

    def compose(self) -> ComposeResult:
        with Vertical(id="confirm-dialog"):
            yield Static(self.question)
            with Horizontal():
                yield Button("Sí, hacerlo", id="confirm-yes", variant="error")
                yield Button("Cancelar", id="confirm-no")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "confirm-yes" and self.on_confirm is not None:
            self.on_confirm()
        self.dismiss()


class OnboardingScreen(ModalScreen):
    """Primer arranque: 30 segundos para dejar la mascota lista."""

    BINDINGS = [Binding("escape", "dismiss", "Saltar")]

    def __init__(self, on_finish=None) -> None:
        super().__init__()
        self.on_finish = on_finish

    def compose(self) -> ComposeResult:
        with Vertical(id="onboarding-dialog"):
            yield Static("🐣 Tu tamagotchi de seguridad necesita un nombre")
            yield Label("¿Cómo lo llamamos?")
            yield Input(value="PetSec", id="pet-name")
            yield Label("¿Cada cuánto revisamos la red (segundos)?")
            yield Input(value="60", id="pet-interval")
            yield Label("¿Activamos el cerebro IA? (s/N)")
            yield Input(value="s", id="pet-ai")
            yield Button("Empezar a vigilar", id="onboarding-go", variant="success")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id != "onboarding-go":
            return
        name = self.query_one("#pet-name", Input).value.strip() or "PetSec"
        raw_interval = self.query_one("#pet-interval", Input).value.strip() or "60"
        try:
            interval = max(15, min(3600, int(raw_interval)))
        except ValueError:
            interval = 60
        raw_ai = self.query_one("#pet-ai", Input).value.strip().lower()
        ai_enabled = raw_ai not in ("n", "no", "0", "off")
        if self.on_finish is not None:
            self.on_finish(name=name, interval=interval, ai_enabled=ai_enabled)
        self.dismiss()
