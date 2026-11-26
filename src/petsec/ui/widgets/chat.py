"""Chat con el cerebro IA dentro de la TUI."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Input, RichLog

from petsec.ui.theme import ACCENT


class ChatPanel(Vertical):
    """Entrada de chat + historial de respuestas del cerebro."""

    def __init__(self) -> None:
        super().__init__(id="chat-panel")
        self._log: RichLog | None = None

    def compose(self) -> ComposeResult:
        yield RichLog(highlight=False, markup=True, wrap=True, id="chat-log")
        yield Input(placeholder="Preguntale a PetSec sobre tu red…", id="chat-input")

    def on_mount(self) -> None:
        self._log = self.query_one("#chat-log", RichLog)

    def show_user(self, text: str) -> None:
        if self._log:
            self._log.write(f"[{ACCENT}]tú >[/] {text}")

    def show_bot(self, text: str) -> None:
        if self._log:
            self._log.write(f"[#4ade80]petsec >[/] {text}")

    def show_system(self, text: str) -> None:
        if self._log:
            self._log.write(f"[#64748b]{text}[/]")
