"""Persistencia JSON atómica y versionada."""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

CURRENT_VERSION = 1


def state_dir() -> Path:
    """Directorio de datos de PetSec."""
    env = os.environ.get("PETSEC_STATE_DIR")
    if env:
        return Path(env).expanduser()
    base = os.environ.get("XDG_STATE_HOME")
    root = Path(base).expanduser() if base else Path.home() / ".local" / "state"
    return root / "petsec"


def default_state_path(demo: bool = False) -> Path:
    """Ruta del estado. El modo demo usa un archivo aparte para no contaminar el real."""
    return state_dir() / ("state-demo.json" if demo else "state.json")


def load(path: Path | str) -> dict[str, Any] | None:
    """Lee el estado. Devuelve None si no existe o está corrupto."""
    p = Path(path)
    try:
        raw = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    return migrate(data)


def save(path: Path | str, data: dict[str, Any]) -> None:
    """Escribe el estado de forma atómica (archivo temporal + os.replace)."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(data)
    payload["version"] = CURRENT_VERSION
    text = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix=f".{p.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, p)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def migrate(data: dict[str, Any]) -> dict[str, Any]:
    """Normaliza un payload de cualquier versión al formato actual."""
    out = dict(data)
    version = out.get("version")
    if not isinstance(version, int) or version > CURRENT_VERSION:
        out["version"] = CURRENT_VERSION
    out.setdefault("pet", {})
    out.setdefault("devices", [])
    out.setdefault("services", [])
    out.setdefault("alerts", [])
    out.setdefault("achievements", [])
    out.setdefault("spend", {"prompt_tokens": 0, "completion_tokens": 0, "reasoning_tokens": 0})
    out.setdefault("config", {})
    return out
