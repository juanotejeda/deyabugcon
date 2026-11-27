"""Widget de la mascota: sprite ASCII animado que refleja su estado."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.reactive import reactive
from textual.widgets import Static

from petsec.pet.state import PetState
from petsec.pet.trend import trend_lines
from petsec.pet.xp import (
    BRANCH_LEVEL,
    PATH_ANALYST,
    PATH_SENTINEL,
    form_title,
    xp_to_next_form,
)
from petsec.ui.theme import DIM, mood_color

SPRITES: dict[str, list[str]] = {
    "egg": [
        [
            "   .-----.",
            "  /       \\",
            " |  (o)   |",
            "  \\  ___  /",
            "   '-----'",
        ],
        [
            "   .-----.",
            "  /       \\",
            " |  (o.)  |",
            "  \\  ___  /",
            "   '-----'",
        ],
    ],
    "cracked_egg": [
        [
            "   .-----.",
            "  /  /-\\  \\",
            " | (o)  / |",
            "  \\  \\|/  /",
            "   '-----'",
        ],
        [
            "   .-----.",
            "  / -/-\\  \\",
            " | (o.) / |",
            "  \\  \\|/  /",
            "   '-----'",
        ],
    ],
    "hatchling": [
        [
            "  /\\_/\\  ",
            " ( o.o ) ",
            "  > ^ <  ",
            "  /|_|\\  ",
        ],
        [
            "  /\\_/\\  ",
            " ( -.o ) ",
            "  > ^ <  ",
            "  /|_|\\  ",
        ],
    ],
    "juvenile": [
        [
            "   /\\_/\\   ",
            "  ( o.o )  ",
            "   > ^ <   ",
            "  /|###|\\  ",
            "   /   \\   ",
        ],
        [
            "   /\\_/\\   ",
            "  ( o.0 )  ",
            "   > ^ <   ",
            "  /|###|\\  ",
            "   /   \\   ",
        ],
    ],
    "sentinel": [
        [
            "    /\\_/\\    ",
            "   ( o.o ) /| ",
            "    > ^ <  |  ",
            "   /|###|\\ |  ",
            "    / | \\  |  ",
            "    ^   ^     ",
        ],
        [
            "    /\\_/\\    ",
            "   ( o.0 ) /| ",
            "    > ^ <  |  ",
            "   /|###|\\ |  ",
            "    / | \\  |  ",
            "    ^   ^     ",
        ],
    ],
    "analyst": [
        [
            "   /\\_/\\    ~",
            "  ( o.o )  / ",
            "   > ^ <  /  ",
            "  /|###|\\/   ",
            "   / | \\     ",
            "  ~  ~  ~    ",
        ],
        [
            "   /\\_/\\    ~",
            "  ( o.0 )  / ",
            "   > ^ <  /  ",
            "  /|###|\\/   ",
            "   / | \\     ",
            "  ~  ~  ~    ",
        ],
    ],
    "guardian": [
        [
            "   /\\__/\\     ",
            "  ( o.o )     ",
            "  |#####|     ",
            "  /|###|\\     ",
            "   /| |\\      ",
            "   /  |  \\    ",
            "   ^  ^  ^    ",
        ],
        [
            "   /\\__/\\     ",
            "  ( o.0 )     ",
            "  |#####|     ",
            "  /|###|\\     ",
            "   /| |\\      ",
            "   /  |  \\    ",
            "   ^  ^  ^    ",
        ],
    ],
}

#: Secuencias mostradas durante la evolución HACIA cada forma (una lista de líneas por frame).
EVOLVE_FRAMES: dict[str, list[list[str]]] = {
    "cracked_egg": [
        [
            "   .-----.",
            "  /       \\",
            " |  (o)   |",
            "  \\  ___  /",
            "   '-----'",
        ],
        [
            "   .-----.",
            "  /   |   \\",
            " |  (o) |  |",
            "  \\  ___  /",
            "   '-----'",
        ],
        [
            "   .-----.",
            "  /  /-\\  \\",
            " | (o)  / |",
            "  \\  \\|/  /",
            "   '-----'",
        ],
    ],
    "hatchling": [
        [
            "   .-----.  .-----.",
            "  /  (o)  \\/ (o)  \\",
            " |    | |      | |",
            "  \\  ___  /  ___  /",
            "   '-----'  '-----'",
        ],
        [
            "   .---. .---.",
            "  / (o) V (o) \\",
            " |   \\   /   |",
            "  \\__________/",
        ],
        [
            "  /\\_/\\  ",
            " ( o.o ) ",
            "  > ^ <  ",
            "  /|_|\\  ",
        ],
    ],
    "juvenile": [
        [
            "   /\\_/\\   ",
            "  ( o.o )  ",
            "   > ^ <   ",
            "  /|_|_|\\  ",
            "   /   \\   ",
        ],
        [
            "   /\\_/\\   ",
            "  ( o.o )  ",
            "   > ^ <   ",
            "  /|###|\\  ",
            "   /   \\   ",
        ],
    ],
    "sentinel": [
        [
            "   *  *  *  ",
            "  *  o.o  * ",
            "   *  ^  *  ",
            "  * /|_|\\ * ",
            "   *  *  *  ",
        ],
        [
            "    /\\_/\\    ",
            "   ( o.o ) /| ",
            "    > ^ <  |  ",
            "   /|###|\\ |  ",
            "    / | \\  |  ",
            "    ^   ^     ",
        ],
    ],
    "analyst": [
        [
            "   *  *  *  ",
            "  *  o.o  * ",
            "   *  ^  *  ",
            "  * /|_|\\ * ",
            "   *  *  *  ",
        ],
        [
            "   /\\_/\\    ~",
            "  ( o.o )  / ",
            "   > ^ <  /  ",
            "  /|###|\\/   ",
            "   / | \\     ",
            "  ~  ~  ~    ",
        ],
    ],
    "guardian": [
        [
            "  *  *  *  *  ",
            " *  o.o  *  * ",
            "  *  ^  *  *  ",
            " * /|_|\\ *  * ",
            "  *  *  *  *  ",
        ],
        [
            "   /\\__/\\     ",
            "  ( o.o )     ",
            "  |#####|     ",
            "  /|###|\\     ",
            "   /| |\\      ",
            "   /  |  \\    ",
            "   ^  ^  ^    ",
        ],
    ],
}

MOOD_FACES = {
    "happy": "",
    "ok": "",
    "worried": "",
    "sick": "  !",
    "asleep": "  z",
}


class PetSprite(Static):
    """Sprite ASCII que anima y cambia con la forma y el ánimo."""

    DEFAULT_CSS = """
    PetSprite { content-align: center middle; height: 9; }
    """

    form = reactive("egg")
    mood = reactive("happy")

    def __init__(self, state: PetState | None = None) -> None:
        super().__init__()
        self._frame = 0
        self._shown_form = state.form if state is not None else "egg"
        self._anim_frames: list[list[str]] = []
        self._anim_index = 0
        self._anim_timer = None
        if state is not None:
            self.form = state.form
            self.mood = state.mood

    def on_mount(self) -> None:
        self._timer = self.set_interval(0.8, self._advance)
        self._paint()

    def _advance(self) -> None:
        if self._anim_frames:
            return
        self._frame = (self._frame + 1) % 2
        self._paint()

    def watch_form(self) -> None:
        if self.form == self._shown_form:
            self._paint()
            return
        self._shown_form = self.form
        self._frame = 0
        frames = EVOLVE_FRAMES.get(self.form)
        if frames and self.is_mounted:
            self._play(frames)
        else:
            self._paint()

    def watch_mood(self) -> None:
        self._paint()

    def _play(self, frames: list[list[str]]) -> None:
        """Reproduce la animación de evolución y vuelve al sprite normal."""
        self._stop_anim()
        self._anim_frames = list(frames)
        self._anim_index = 0
        self._paint_frame(self._anim_frames[0])
        self._anim_timer = self.set_interval(0.28, self._advance_anim)

    def _advance_anim(self) -> None:
        self._anim_index += 1
        if self._anim_index >= len(self._anim_frames):
            self._stop_anim()
            self._paint()
            return
        self._paint_frame(self._anim_frames[self._anim_index])

    def _stop_anim(self) -> None:
        if self._anim_timer is not None:
            self._anim_timer.stop()
            self._anim_timer = None
        self._anim_frames = []

    def _paint(self) -> None:
        if not self.is_mounted:
            return
        frames = SPRITES.get(self.form, SPRITES["egg"])
        self._paint_frame(frames[self._frame % len(frames)])

    def _paint_frame(self, art: list[str]) -> None:
        if not self.is_mounted:
            return
        self.update(f"[{mood_color(self.mood)}]{chr(10).join(art)}[/]")


class PetPanel(Vertical):
    """Panel izquierdo: nombre, sprite, ánimo y estado vital."""

    def __init__(self, state: PetState) -> None:
        super().__init__(id="pet-panel")
        self.state = state

    def compose(self) -> ComposeResult:
        yield Static(self.state.name, id="pet-name")
        yield PetSprite(self.state)
        yield Static("", id="pet-mood")

    def refresh_state(self, state: PetState) -> None:
        self.state = state
        sprite = self.query_one(PetSprite)
        sprite.form = state.form
        sprite.mood = state.mood
        mood = self.query_one("#pet-mood", Static)
        missing, total, next_title = xp_to_next_form(state.xp, state.current_path())
        lines = [
            f"[{mood_color(state.mood)}]{state.mood}[/]",
            f"hambre {state.hunger:.0f} · energía {state.energy:.0f}",
            f"nivel {state.level} · {state.xp} XP · {form_title(state.form)}",
        ]
        if next_title:
            lines.append(f"próxima: {next_title} ({missing}/{total} XP)")
        lines.append(self._path_line(state))
        for label, spark in trend_lines(state.cycles, limit=24):
            if spark:
                lines.append(f"[{DIM}]{label}: {spark}[/]")
        mood.update("\n".join(lines))

    def _path_line(self, state: PetState) -> str:
        """Muestra la ruta elegida o el perfil que se está construyendo."""
        if state.level >= BRANCH_LEVEL:
            return f"ruta: {form_title(state.current_path())}"
        sentinel = state.path_points.get(PATH_SENTINEL, 0)
        analyst = state.path_points.get(PATH_ANALYST, 0)
        return f"rastro: Centinela {sentinel} · Analista {analyst}"
