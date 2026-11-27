"""Estado de la mascota: vida, decaimiento y persistencia."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from petsec.pet import xp as xp_mod
from petsec.store.jsonstore import default_state_path, load, save

MOODS = ("happy", "ok", "worried", "sick", "asleep")
FORMS = xp_mod.FORM_ORDER


@dataclass
class PetState:
    """Estado completo de la mascota y su red adoptada."""

    name: str = "PetSec"
    mood: str = "happy"
    hunger: float = 85.0
    energy: float = 90.0
    xp: int = 0
    level: int = 1
    form: str = "egg"
    born_at: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)
    devices: list[dict[str, Any]] = field(default_factory=list)
    services: list[dict[str, Any]] = field(default_factory=list)
    alerts: list[dict[str, Any]] = field(default_factory=list)
    achievements: list[str] = field(default_factory=list)
    cycles: list[dict[str, Any]] = field(default_factory=list)
    #: Puntos que inclinan la ruta evolutiva (Centinela vs Analista).
    path_points: dict[str, int] = field(
        default_factory=lambda: {xp_mod.PATH_SENTINEL: 0, xp_mod.PATH_ANALYST: 0}
    )
    #: Ruta elegida al llegar a la etapa de ramificación (inmutable después).
    path_choice: str | None = None
    spend: dict[str, int] = field(
        default_factory=lambda: {"prompt_tokens": 0, "completion_tokens": 0, "reasoning_tokens": 0}
    )
    config: dict[str, Any] = field(default_factory=dict)
    #: Ruta del archivo de estado (no se serializa).
    path: Path | str | None = None

    # -- ciclo de vida -------------------------------------------------
    def tick(self, now: float | None = None, decay_per_hour: float = 3.0) -> None:
        """Decaimiento por reloj: el paso del tiempo consume hambre y energía."""
        now = time.time() if now is None else now
        elapsed_h = max(0.0, (now - self.last_seen) / 3600.0)
        if elapsed_h <= 0:
            return
        self.hunger = clamp(self.hunger - decay_per_hour * elapsed_h)
        self.energy = clamp(self.energy - decay_per_hour * elapsed_h)
        self.last_seen = now

    def eat(self, amount: float = 1.0) -> None:
        """Consumir paquetes: cada servicio escaneado le quita un poco de hambre."""
        self.hunger = clamp(self.hunger - amount)

    def unapproved_devices(self) -> list[dict[str, Any]]:
        """Equipos nuevos que todavía no fueron aprobados por el usuario."""
        return [d for d in self.devices if not d.get("approved", True)]

    def approve_device(self, ip: str) -> bool:
        """Aprueba un equipo nuevo. Devuelve True si cambió algo."""
        for device in self.devices:
            if device.get("ip") == ip:
                if device.get("approved", True):
                    return False
                device["approved"] = True
                return True
        return False

    def feed(self, amount: float = 20.0) -> None:
        self.hunger = clamp(self.hunger + amount)

    def rest(self, amount: float = 25.0) -> None:
        self.energy = clamp(self.energy + amount)

    # -- evolución -------------------------------------------------------
    def record_path_action(self, action: str) -> None:
        """Registra una acción que inclina la ruta de evolución."""
        path = xp_mod.PATH_ACTIONS.get(action)
        if path is None:
            return
        self.path_points[path] = self.path_points.get(path, 0) + 1

    def current_path(self) -> str:
        """Ruta de la mascota: la elegida si ya existe, si no la que se perfila."""
        if self.path_choice:
            return self.path_choice
        return xp_mod.path_from_points(self.path_points)

    def sync_evolution(self) -> str | None:
        """Recalcula nivel y forma. Devuelve la forma nueva si hubo evolución."""
        level = xp_mod.level_for_xp(self.xp)
        self.level = level
        if level >= xp_mod.BRANCH_LEVEL and not self.path_choice:
            self.path_choice = xp_mod.path_from_points(self.path_points)
        form = xp_mod.form_for_level(level, self.current_path())
        if form != self.form:
            self.form = form
            return form
        return None

    # -- serialización --------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        """Payload completo en el formato del archivo de estado."""
        return {
            "pet": {
                "name": self.name,
                "mood": self.mood,
                "hunger": round(self.hunger, 2),
                "energy": round(self.energy, 2),
                "xp": self.xp,
                "level": self.level,
                "form": self.form,
                "born_at": self.born_at,
                "last_seen": self.last_seen,
                "path_points": dict(self.path_points),
                "path_choice": self.path_choice,
            },
            "devices": self.devices,
            "services": self.services,
            "alerts": self.alerts,
            "achievements": self.achievements,
            "cycles": self.cycles,
            "spend": dict(self.spend),
            "config": dict(self.config),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PetState:
        pet = data.get("pet") or {}
        spend = data.get("spend") or {}
        points = pet.get("path_points") or {}
        choice = pet.get("path_choice")
        return cls(
            name=pet.get("name", "PetSec"),
            mood=pet.get("mood", "happy"),
            hunger=float(pet.get("hunger", 85.0)),
            energy=float(pet.get("energy", 90.0)),
            xp=int(pet.get("xp", 0)),
            level=int(pet.get("level", 1)),
            form=pet.get("form", "egg"),
            born_at=float(pet.get("born_at", time.time())),
            last_seen=float(pet.get("last_seen", time.time())),
            path_points={
                xp_mod.PATH_SENTINEL: int(points.get(xp_mod.PATH_SENTINEL, 0)),
                xp_mod.PATH_ANALYST: int(points.get(xp_mod.PATH_ANALYST, 0)),
            },
            path_choice=choice if choice in xp_mod.PATHS else None,
            devices=list(data.get("devices") or []),
            services=list(data.get("services") or []),
            alerts=list(data.get("alerts") or []),
            achievements=list(data.get("achievements") or []),
            cycles=list(data.get("cycles") or []),
            spend={
                "prompt_tokens": int(spend.get("prompt_tokens", 0)),
                "completion_tokens": int(spend.get("completion_tokens", 0)),
                "reasoning_tokens": int(spend.get("reasoning_tokens", 0)),
            },
            config=dict(data.get("config") or {}),
        )

    def save(self, path: Path | str | None = None) -> None:
        save(path or self.path or default_state_path(), self.to_dict())

    @classmethod
    def load(
        cls,
        path: Path | str | None = None,
        now_fn: Callable[[], float] | None = None,
    ) -> PetState:
        target = path or default_state_path()
        data = load(target)
        if data is None:
            state = cls()
            state.path = target
            return state
        state = cls.from_dict(data)
        state.path = target
        state.tick(now=now_fn() if now_fn else None)
        return state


def clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))
