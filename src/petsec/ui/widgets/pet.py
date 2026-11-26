"""Widget de la mascota: sprite ASCII animado que refleja su estado."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.reactive import reactive
from textual.widgets import Static

from petsec.pet.state import PetState
from petsec.pet.trend import trend_lines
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
    "hatch": [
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
    "adult": [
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
    "guardian": [
        [
            "   /\\_/\\    ",
            "  ( o.o )   ",
            "  |#####|   ",
            "  /|###|\\   ",
            "   /| |\\    ",
            "   /  |  \\  ",
        ],
        [
            "   /\\_/\\    ",
            "  ( 0.o )   ",
            "  |#####|   ",
            "  /|###|\\   ",
            "   /| |\\    ",
            "   /  |  \\  ",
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
    PetSprite { content-align: center middle; height: 10; }
    """

    form = reactive("egg")
    mood = reactive("happy")

    def __init__(self, state: PetState | None = None) -> None:
        super().__init__()
        self._frame = 0
        if state is not None:
            self.form = state.form
            self.mood = state.mood

    def on_mount(self) -> None:
        self._timer = self.set_interval(0.8, self._advance)
        self._paint()

    def _advance(self) -> None:
        self._frame = (self._frame + 1) % 2
        self._paint()

    def watch_form(self) -> None:
        self._paint()

    def watch_mood(self) -> None:
        self._paint()

    def _paint(self) -> None:
        frames = SPRITES.get(self.form, SPRITES["egg"])
        art = "\n".join(frames[self._frame % len(frames)])
        self.update(f"[{mood_color(self.mood)}]{art}[/]")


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
        lines = [
            f"[{mood_color(state.mood)}]{state.mood}[/]",
            f"hambre {state.hunger:.0f} · energía {state.energy:.0f}",
            f"nivel {state.level} · {state.xp} XP · {state.form}",
        ]
        for label, spark in trend_lines(state.cycles, limit=24):
            if spark:
                lines.append(f"[{DIM}]{label}: {spark}[/]")
        mood.update("\n".join(lines))
