"""Pantallas modales de PetSec: onboarding, historial y confirmaciones."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, RichLog, Static

from petsec.pet.trend import trend_lines
from petsec.store import audit


class HistoryScreen(ModalScreen):
    """Historial completo de eventos registrados."""

    BINDINGS = [("escape", "dismiss", "Cerrar")]

    def __init__(self, cycles: list | None = None) -> None:
        super().__init__()
        self.cycles = cycles or []

    def compose(self) -> ComposeResult:
        with Vertical(id="history-dialog"):
            yield Static("Historial de eventos")
            yield RichLog(id="history-log")

    def on_mount(self) -> None:
        log = self.query_one("#history-log", RichLog)
        events = audit.recent(200)
        if not events:
            log.write("Todavía no hay eventos registrados.")
        for event in events:
            log.write(f"[#94a3b8]{event.get('at', 0):.0f}[/] [{event.get('kind')}] {event}")
        self.show_cycles(self.cycles)

    def show_cycles(self, cycles: list[dict]) -> None:
        """Agrega al modal el historial de ciclos y su tendencia."""
        log = self.query_one("#history-log", RichLog)
        cycles = cycles or self.cycles
        if not cycles:
            return
        log.write("")
        log.write("[#7dd3fc]--- Tendencia por ciclo ---[/]")
        for label, spark in trend_lines(cycles):
            log.write(f"[#94a3b8]{label:<10}[/] {spark}")
        log.write("")
        log.write("[#7dd3fc]--- Últimos ciclos ---[/]")
        for cycle in cycles[-10:]:
            log.write(
                f"[#94a3b8]{cycle.get('at', 0):.0f}[/] "
                f"equipos {cycle.get('devices', 0)} · "
                f"servicios {cycle.get('services', 0)} · "
                f"alertas {cycle.get('alerts', 0)}"
            )


class HelpScreen(ModalScreen):
    """Ayuda: lista de atajos y qué hace cada uno."""

    BINDINGS = [("escape", "dismiss", "Cerrar"), ("q", "dismiss", "Cerrar")]

    SHORTCUTS: tuple[tuple[str, str], ...] = (
        ("s", "Escaneo manual de la red (ping sweep + puertos)"),
        ("r", "Ciclo inmediato: vuelve a vigilar y compara con el snapshot"),
        ("p", "Pausar o reanudar el ciclo automático"),
        ("c", "Escribirle al cerebro IA"),
        ("w", "Chat grande o pequeño (para leer respuestas largas)"),
        ("h", "Enfocar el historial del chat (PgUp/PgDn para recorrerlo)"),
        ("l", "Historial de eventos y tendencia por ciclo"),
        ("a", "Aprobar los equipos nuevos que encontró"),
        ("x", "Descartar las alertas activas (pide confirmación)"),
        ("e", "Reporte diario generado por la IA"),
        ("f", "Alimentar a la mascota"),
        ("d", "Refrescar los paneles"),
        ("?", "Esta ayuda"),
        ("q", "Salir"),
    )

    def compose(self) -> ComposeResult:
        with Vertical(id="help-dialog"):
            yield Static("Atajos de PetSec")
            yield RichLog(id="help-log")

    def on_mount(self) -> None:
        log = self.query_one("#help-log", RichLog)
        for key, description in self.SHORTCUTS:
            log.write(f"[#7dd3fc]{key:<4}[/] {description}")
        log.write("")
        log.write(
            "[#94a3b8]En el chat: Enter envía · con el historial enfocado, "
            "PgUp/PgDn lo recorren.[/]"
        )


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


class ApproveScreen(ModalScreen):
    """Aprueba equipos nuevos detectados en la red."""

    BINDINGS = [Binding("escape", "dismiss", "Cerrar")]

    def __init__(self, devices: list, on_approve=None) -> None:
        super().__init__()
        self.devices = devices
        self.on_approve = on_approve

    def compose(self) -> ComposeResult:
        with Vertical(id="approve-dialog"):
            yield Static("Equipos nuevos sin aprobar")
            if not self.devices:
                yield Static("No hay equipos pendientes.")
            for device in self.devices:
                ip = device.get("ip", "?")
                mac = device.get("mac") or "MAC desconocida"
                yield Button(f"Aprobar {ip} ({mac})", id=f"approve-{ip}")
            yield Button("Cerrar", id="approve-close")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id or ""
        if button_id.startswith("approve-"):
            ip = button_id.removeprefix("approve-")
            if self.on_approve is not None:
                self.on_approve(ip)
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
