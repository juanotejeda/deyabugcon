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

#pet-panel {
    width: 34;
    border: round #7dd3fc;
    padding: 1 1;
}

#side-panel {
    width: 1fr;
}

#log-panel {
    height: 1fr;
    border: round #334155;
}

#status-panel {
    height: 14;
    border: round #334155;
}

#chat-panel {
    height: 12;
    border: round #7dd3fc;
}

#pet-name {
    text-style: bold;
    color: #7dd3fc;
    content-align: center middle;
}

#pet-sprite {
    content-align: center middle;
    height: 12;
}

#pet-mood {
    content-align: center middle;
}

#status-bar {
    dock: bottom;
    height: 1;
    background: #111827;
    color: #94a3b8;
}
"""


def severity_style(severity: str) -> str:
    return {"critical": DANGER, "medium": WARN, "low": ACCENT, "info": DIM}.get(severity, DIM)
