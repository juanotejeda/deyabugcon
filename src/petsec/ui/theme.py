"""Tema visual de PetSec: paleta propia y helpers de estilo."""

from __future__ import annotations

from rich.theme import Theme

PETSEC_THEME = Theme(
    {
        "petsec.accent": "#7dd3fc",
        "petsec.ok": "#4ade80",
        "petsec.warn": "#fbbf24",
        "petsec.danger": "#f87171",
        "petsec.dim": "#94a3b8",
        "petsec.bg": "#0b1120",
        "petsec.panel": "#111827",
    },
)

ACCENT = "#7dd3fc"
OK = "#4ade80"
WARN = "#fbbf24"
DANGER = "#f87171"
DIM = "#94a3b8"

MOOD_STYLE = {
    "happy": OK,
    "ok": ACCENT,
    "worried": WARN,
    "sick": DANGER,
    "asleep": DIM,
}


def mood_color(mood: str) -> str:
    return MOOD_STYLE.get(mood, DIM)


APP_CSS = """
Screen {
    background: #0b1120;
}

Horizontal {
    height: 1fr !important;
}

#pet-panel {
    width: 42 !important;
    height: 1fr !important;
    border: round #7dd3fc;
    padding: 1 1;
}

#side-panel {
    width: 1fr !important;
    height: 1fr !important;
}

#log-panel {
    height: 1fr !important;
    min-height: 6 !important;
    border: round #334155;
}

#log-panel RichLog {
    height: 1fr !important;
}

#log-panel Static {
    height: 1 !important;
}

#status-panel {
    height: 15 !important;
    border: round #334155;
}

#chat-panel {
    height: 14 !important;
    border: round #7dd3fc;
}

/* Modo expandido (tecla w): el chat se come la pantalla para leer bien. */
#chat-panel.expanded {
    height: 70% !important;
}

#chat-panel RichLog {
    height: 1fr !important;
    min-height: 6 !important;
    overflow-y: auto;
    scrollbar-size-vertical: 1;
    padding: 0 1;
}

#chat-answer {
    height: auto !important;
    max-height: 10 !important;
    padding: 0 1;
}

#chat-input {
    height: 3 !important;
}

#status-panel Static {
    height: auto;
}

#pet-name {
    text-style: bold;
    color: #7dd3fc;
    content-align: center middle;
}

#pet-sprite {
    content-align: center middle;
    height: 12 !important;
}

#pet-mood {
    content-align: center middle;
}

#onboarding-dialog {
    width: 60;
    height: auto;
    padding: 1 2;
    border: round #7dd3fc;
    background: #111827;
}

#confirm-dialog {
    width: 54;
    height: auto;
    padding: 1 2;
    border: round #f87171;
    background: #111827;
}

#help-dialog {
    width: 80;
    height: auto;
    max-height: 80%;
    padding: 0 1;
    border: round #7dd3fc;
    background: #111827;
}

#history-dialog {
    width: 90;
    height: 80%;
    padding: 0 1;
    border: round #7dd3fc;
    background: #111827;
}

#onboarding-dialog Input {
    margin-bottom: 1;
}

#status-bar {
    height: 1 !important;
    background: #111827;
    color: #94a3b8;
    padding: 0 1;
}
"""


def severity_style(severity: str) -> str:
    return {"critical": DANGER, "medium": WARN, "low": ACCENT, "info": DIM}.get(severity, DIM)
