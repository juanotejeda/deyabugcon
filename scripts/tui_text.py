"""Renderiza la TUI de PetSec a texto plano (para revisar el layout sin terminal).

Uso: uv run python scripts/tui_text.py [ancho] [alto]
"""

from __future__ import annotations

import asyncio
import sys

from petsec.pet.brain import Budget
from petsec.ui.app import PetSecApp


class _FakeBrain:
    """Cerebro falso: el render no debe llamar al proxy."""

    def __init__(self) -> None:
        self.budget = Budget()
        self.model = "fake"

    @property
    def available(self) -> bool:
        return True

    @property
    def status(self) -> str:
        return "IA: fake"

    async def explain_events(self, events, context=""):
        return "explicación de prueba"

    async def chat(self, question, context=""):
        return "respuesta de prueba"


async def main() -> int:
    width = int(sys.argv[1]) if len(sys.argv) > 1 else 110
    height = int(sys.argv[2]) if len(sys.argv) > 2 else 32
    app = PetSecApp(demo=True, brain=_FakeBrain())
    async with app.run_test(size=(width, height)) as pilot:
        await pilot.pause()
        await asyncio.sleep(0.3)
        await pilot.pause()
        await app._cycle()
        for _ in range(4):
            await pilot.pause()
            await asyncio.sleep(0.2)
        screen = app.screen
        strips = screen._compositor.render_strips(screen.size)
        for strip in strips:
            print(strip.text.rstrip())
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
