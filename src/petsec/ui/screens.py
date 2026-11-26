"""Pantalla modal con el historial de eventos (auditoría)."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import RichLog, Static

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
