"""XP, niveles, formas de evolución y logros."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

FORM_ORDER = ("egg", "hatch", "adult", "guardian")

#: XP acumulado necesario para alcanzar cada nivel (índice 0 = nivel 1).
LEVEL_THRESHOLDS = (0, 100, 250, 500, 900, 1400, 2000, 2800, 3800, 5000)

#: XP que se gana por cada acción relevante.
XP_REWARDS = {
    "cycle": 5,
    "scan": 10,
    "alert": 15,
    "new_device": 20,
    "explanation": 3,
    "chat": 2,
}


def xp_for_level(level: int) -> int:
    """XP total necesario para llegar a `level` (1-based)."""
    idx = max(0, min(level, len(LEVEL_THRESHOLDS)) - 1)
    return LEVEL_THRESHOLDS[idx]


def level_for_xp(xp: int) -> int:
    """Nivel correspondiente a un total de XP."""
    level = 1
    for idx, threshold in enumerate(LEVEL_THRESHOLDS, start=1):
        if xp >= threshold:
            level = idx
    return level


def form_for_level(level: int) -> str:
    """Forma de la mascota según el nivel."""
    if level <= 1:
        return "egg"
    if level <= 3:
        return "hatch"
    if level <= 6:
        return "adult"
    return "guardian"


def xp_to_next_level(xp: int) -> tuple[int, int]:
    """(faltante, total) de XP para el siguiente nivel."""
    level = level_for_xp(xp)
    current = xp_for_level(level)
    nxt = xp_for_level(level + 1)
    if nxt <= current:
        return 0, 0
    return max(0, nxt - xp), nxt - current


@dataclass(frozen=True)
class Achievement:
    """Logro desbloqueable con su condición."""

    id: str
    title: str
    description: str
    condition: Callable[[dict[str, Any]], bool]


ACHIEVEMENTS: tuple[Achievement, ...] = (
    Achievement(
        "first_alert",
        "Primera alerta",
        "Tu mascota detecta su primera alerta",
        lambda s: s.get("alerts", 0) > 0,
    ),
    Achievement(
        "first_device",
        "Vecino",
        "Descubriste tu primer equipo en la red",
        lambda s: s.get("devices", 0) > 0,
    ),
    Achievement(
        "new_device",
        "Intruso",
        "Detectaste un equipo nuevo en la red",
        lambda s: s.get("new_devices", 0) > 0,
    ),
    Achievement(
        "full_scan", "Cartógrafo", "Escaneaste la red completa", lambda s: bool(s.get("full_scan"))
    ),
    Achievement(
        "cert_warning",
        "Certificado flojo",
        "Viste un certificado por vencer",
        lambda s: s.get("cert_warnings", 0) > 0,
    ),
    Achievement(
        "recovery",
        "Vigilante",
        "Viste una recuperación de servicio",
        lambda s: s.get("recoveries", 0) > 0,
    ),
    Achievement("level_3", "Cría", "Llegaste al nivel 3", lambda s: s.get("level", 0) >= 3),
    Achievement("level_7", "Guardián", "Llegaste al nivel 7", lambda s: s.get("level", 0) >= 7),
)


def evaluate_achievements(stats: dict[str, Any]) -> list[str]:
    """IDs de logros cumplidos para las estadísticas dadas."""
    return [a.id for a in ACHIEVEMENTS if a.condition(stats)]


def achievement_catalog() -> list[dict[str, str]]:
    return [{"id": a.id, "title": a.title, "description": a.description} for a in ACHIEVEMENTS]
