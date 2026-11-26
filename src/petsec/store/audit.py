"""Log de eventos append-only (JSONL) consultable."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from petsec.store.jsonstore import state_dir


def audit_path(demo: bool = False) -> Path:
    """Ruta del log de eventos (el modo demo usa su propio archivo)."""
    return state_dir() / ("audit-demo.jsonl" if demo else "audit.jsonl")


def record(
    event: dict[str, Any],
    path: Path | str | None = None,
    demo: bool = False,
) -> dict[str, Any]:
    """Agrega un evento al log y lo devuelve (con `at` y `id`)."""
    target = Path(path) if path is not None else audit_path(demo)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(event)
    payload.setdefault("at", time.time())
    payload.setdefault("id", f"{int(payload['at'] * 1000):x}")
    with target.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
    return payload


def recent(
    n: int = 50,
    path: Path | str | None = None,
    demo: bool = False,
) -> list[dict[str, Any]]:
    """Últimos n eventos, del más nuevo al más viejo."""
    target = Path(path) if path is not None else audit_path(demo)
    if not target.exists():
        return []
    events = [e for e in _read_all(target) if isinstance(e, dict)]
    return list(reversed(events))[:n]


def query(
    kind: str | None = None,
    since: float | None = None,
    path: Path | str | None = None,
    demo: bool = False,
) -> list[dict[str, Any]]:
    """Eventos filtrados por tipo y/o timestamp, del más nuevo al más viejo."""
    target = Path(path) if path is not None else audit_path(demo)
    out = []
    for event in _read_all(target):
        if not isinstance(event, dict):
            continue
        if kind is not None and event.get("kind") != kind:
            continue
        if since is not None and float(event.get("at", 0)) < since:
            continue
        out.append(event)
    return list(reversed(out))


def _read_all(target: Path) -> list[Any]:
    events: list[Any] = []
    try:
        with target.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    except OSError:
        return []
    return events
