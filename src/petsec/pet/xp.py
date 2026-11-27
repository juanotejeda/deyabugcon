"""XP, niveles, etapas evolutivas, ramas y logros."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

#: Formas de la mascota, en orden evolutivo.
FORM_ORDER = ("egg", "cracked_egg", "hatchling", "juvenile", "sentinel", "analyst", "guardian")

#: Rutas posibles desde la etapa "joven".
PATH_SENTINEL = "sentinel"
PATH_ANALYST = "analyst"
PATHS = (PATH_SENTINEL, PATH_ANALYST)

#: XP acumulado necesario para alcanzar cada nivel (índice 0 = nivel 1).
LEVEL_THRESHOLDS = (0, 100, 250, 500, 900, 1400, 2000, 2800, 3800, 5000)

#: Nivel en el que la mascota elige su ruta de evolución.
BRANCH_LEVEL = 7
#: Nivel en el que toda ruta converge en la forma final.
FINAL_LEVEL = 9

#: XP que se gana por cada acción relevante.
XP_REWARDS = {
    "cycle": 5,
    "scan": 10,
    "alert": 15,
    "new_device": 20,
    "explanation": 3,
    "chat": 2,
}

#: Acciones del usuario que inclinan la ruta evolutiva.
PATH_ACTIONS: dict[str, str] = {
    "approve": PATH_SENTINEL,
    "chat": PATH_ANALYST,
    "report": PATH_ANALYST,
    "explanation": PATH_ANALYST,
}

#: Títulos de cada forma (incluye los nombres legacy de la v1 para estados viejos).
FORM_TITLES = {
    "egg": "Huevo",
    "cracked_egg": "Huevo agrietado",
    "hatchling": "Cría",
    "juvenile": "Joven",
    "sentinel": "Centinela",
    "analyst": "Analista",
    "guardian": "Guardián",
    "hatch": "Cría",
    "adult": "Joven",
}


@dataclass(frozen=True)
class Stage:
    """Etapa evolutiva: un tramo de niveles con una o dos formas posibles."""

    id: str
    level: int
    title: str
    forms: tuple[str, ...]
    description: str


#: Las etapas, en orden. La etapa "branch" tiene dos formas posibles.
STAGES: tuple[Stage, ...] = (
    Stage("egg", 1, "Huevo", ("egg",), "Acabas de nacer: todavía no sabés qué guardás."),
    Stage("cracked_egg", 3, "Huevo agrietado", ("cracked_egg",), "Se escucha algo adentro."),
    Stage("hatchling", 4, "Eclosión", ("hatchling",), "Salió del huevo con los ojos abiertos."),
    Stage("juvenile", 5, "Joven", ("juvenile",), "Aprende a distinguir un equipo de una amenaza."),
    Stage(
        "branch",
        BRANCH_LEVEL,
        "Ruta",
        (PATH_SENTINEL, PATH_ANALYST),
        "Tu forma se define por cómo cuidás la red.",
    ),
    Stage("final", FINAL_LEVEL, "Guardián", ("guardian",), "La forma final: ya no duerme."),
)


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


def stage_for_level(level: int) -> Stage:
    """Etapa evolutiva correspondiente a un nivel."""
    stage = STAGES[0]
    for candidate in STAGES:
        if level >= candidate.level:
            stage = candidate
    return stage


def form_for_level(level: int, path: str = PATH_SENTINEL) -> str:
    """Forma de la mascota según el nivel y la ruta elegida."""
    stage = stage_for_level(level)
    if stage.id == "branch":
        return path if path in PATHS else PATH_SENTINEL
    return stage.forms[0]


def path_from_points(points: dict[str, int]) -> str:
    """Ruta que corresponde a los puntos acumulados (empate → Centinela)."""
    sentinel = int(points.get(PATH_SENTINEL, 0))
    analyst = int(points.get(PATH_ANALYST, 0))
    if analyst > sentinel:
        return PATH_ANALYST
    return PATH_SENTINEL


def form_title(form: str) -> str:
    """Nombre legible de una forma."""
    return FORM_TITLES.get(form, form)


def evolution_catalog() -> list[dict[str, Any]]:
    """Catálogo de etapas para mostrarlo en la TUI."""
    return [
        {
            "id": stage.id,
            "level": stage.level,
            "title": stage.title,
            "forms": list(stage.forms),
            "description": stage.description,
        }
        for stage in STAGES
    ]


def evolution_message(old_form: str, new_form: str) -> str:
    """Mensaje de evolución para el log y la TUI."""
    stage = next((s for s in STAGES if new_form in s.forms), None)
    suffix = f" ({stage.title})" if stage else ""
    return f"¡EVOLUCIÓN! {form_title(old_form)} → {form_title(new_form)}{suffix}"


def xp_to_next_level(xp: int) -> tuple[int, int]:
    """(faltante, total) de XP para el siguiente nivel."""
    level = level_for_xp(xp)
    current = xp_for_level(level)
    nxt = xp_for_level(level + 1)
    if nxt <= current:
        return 0, 0
    return max(0, nxt - xp), nxt - current


def xp_to_next_form(xp: int, path: str = PATH_SENTINEL) -> tuple[int, int, str]:
    """(faltante, total, título) de XP hasta la próxima forma."""
    level = level_for_xp(xp)
    following = next((s for s in STAGES if s.level > level), None)
    if following is None:
        return 0, 0, ""
    current = xp_for_level(level)
    target = xp_for_level(following.level)
    total = target - current
    title = following.title
    if following.id == "branch":
        title = form_title(form_for_level(following.level, path))
    return max(0, target - xp), total, title


@dataclass(frozen=True)
class Achievement:
    """Logro desbloqueable con su condición."""

    id: str
    title: str
    description: str
    condition: Callable[[dict[str, Any]], bool]


_EVOLVED_FORMS = {"hatchling", "juvenile", "sentinel", "analyst", "guardian"}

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
    Achievement(
        "hatched",
        "Eclosión",
        "Tu huevo se rompió",
        lambda s: s.get("form") in _EVOLVED_FORMS,
    ),
    Achievement("level_3", "Grieta", "Llegaste al nivel 3", lambda s: s.get("level", 0) >= 3),
    Achievement("level_5", "Joven", "Llegaste al nivel 5", lambda s: s.get("level", 0) >= 5),
    Achievement(
        "level_7",
        "Tu propia ruta",
        "Llegaste al nivel 7 y elegiste ruta",
        lambda s: s.get("level", 0) >= 7,
    ),
    Achievement("level_9", "Guardián", "Llegaste al nivel 9", lambda s: s.get("level", 0) >= 9),
)


def evaluate_achievements(stats: dict[str, Any]) -> list[str]:
    """IDs de logros cumplidos para las estadísticas dadas."""
    return [a.id for a in ACHIEVEMENTS if a.condition(stats)]


def achievement_catalog() -> list[dict[str, str]]:
    return [{"id": a.id, "title": a.title, "description": a.description} for a in ACHIEVEMENTS]
