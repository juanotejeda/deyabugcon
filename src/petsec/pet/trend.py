"""Tendencia: historial de ciclos y sparklines para ver la evolución de la red."""

from __future__ import annotations

from typing import Any

MAX_CYCLES = 120

BLOCKS = "▁▂▃▄▅▆▇█"


def sparkline(values: list[float]) -> str:
    """Convierte una serie de números en una sparkline de bloques Unicode."""
    if not values:
        return ""
    if len(values) == 1:
        return BLOCKS[0]
    low = min(values)
    high = max(values)
    span = high - low
    out = []
    for value in values:
        if span <= 0:
            out.append(BLOCKS[3])
            continue
        index = int(round((value - low) / span * (len(BLOCKS) - 1)))
        out.append(BLOCKS[max(0, min(len(BLOCKS) - 1, index))])
    return "".join(out)


def record_cycle(
    cycles: list[dict[str, Any]],
    devices: int,
    services: int,
    alerts: int,
    at: float,
    limit: int = MAX_CYCLES,
) -> list[dict[str, Any]]:
    """Agrega un ciclo al historial y recorta al límite."""
    cycles.append(
        {
            "at": at,
            "devices": devices,
            "services": services,
            "alerts": alerts,
        }
    )
    return cycles[-limit:]


def series(cycles: list[dict[str, Any]], key: str, limit: int = 30) -> list[float]:
    """Serie de un campo del historial (los últimos `limit` ciclos)."""
    return [float(c.get(key, 0)) for c in cycles[-limit:]]


def trend_lines(cycles: list[dict[str, Any]], limit: int = 30) -> list[tuple[str, str]]:
    """Líneas (etiqueta, sparkline) con la tendencia de los últimos ciclos."""
    if not cycles:
        return []
    return [
        ("equipos", sparkline(series(cycles, "devices", limit))),
        ("servicios", sparkline(series(cycles, "services", limit))),
        ("alertas", sparkline(series(cycles, "alerts", limit))),
    ]
