"""Chat con el cerebro IA dentro de la TUI."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Input, RichLog, Static

from petsec.ui.theme import ACCENT


class ChatPanel(Vertical):
    """Entrada de chat + historial de respuestas del cerebro."""

    def __init__(self) -> None:
        super().__init__(id="chat-panel")
        self._log: RichLog | None = None
        self._answer: Static | None = None
        self._pending = ""

    def compose(self) -> ComposeResult:
        yield Static("Chat con el cerebro IA", classes="panel-title")
        yield RichLog(highlight=False, markup=True, wrap=True, id="chat-log")
        yield Static("", id="chat-answer")
        yield Input(placeholder="Preguntale a PetSec sobre tu red…", id="chat-input")

    def on_mount(self) -> None:
        self._log = self.query_one("#chat-log", RichLog)
        self._answer = self.query_one("#chat-answer", Static)

    def show_user(self, text: str) -> None:
        if self._log:
            self._log.write(f"[{ACCENT}]tú >[/] {text}")

    def show_bot(self, text: str) -> None:
        if self._log:
            self._log.write(f"[#4ade80]petsec >[/] {text}")

    def show_system(self, text: str) -> None:
        if self._log:
            self._log.write(f"[#64748b]{text}[/]")

    # -- streaming -------------------------------------------------------
    def start_stream(self) -> None:
        """Prepara la respuesta en curso (se escribe debajo del historial)."""
        self._pending = ""
        if self._answer:
            self._answer.update("[#4ade80]petsec >[/] ")

    def write_chunk(self, text: str) -> None:
        """Agrega un fragmento a la respuesta en curso."""
        self._pending += text
        if self._answer:
            self._answer.update(f"[#4ade80]petsec >[/] {self._pending}")

    def end_stream(self) -> None:
        """Cierra la respuesta en curso y la deja en el historial."""
        if self._log and self._pending:
            self._log.write(f"[#4ade80]petsec >[/] {self._pending}")
        self._pending = ""
        if self._answer:
            self._answer.update("")
