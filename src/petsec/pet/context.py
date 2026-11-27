"""Contexto textual del estado para el cerebro IA (acotado y estable)."""

from __future__ import annotations

from petsec.pet.posture import assess
from petsec.pet.state import PetState

MAX_CONTEXT_CHARS = 2000


def snapshot_context(state: PetState, max_devices: int = 12, max_services: int = 12) -> str:
    """Snapshot compacto de la red para mandar como prefijo estable del prompt."""
    devices = ", ".join(
        f"{d.get('ip')}{'/' + d['mac'] if d.get('mac') else ''}"
        for d in state.devices[:max_devices]
    )
    services = ", ".join(
        f"{s.get('host')}:{s.get('port')}/{s.get('service')}" for s in state.services[:max_services]
    )
    alerts = ", ".join(
        f"{a.get('kind')} {a.get('host')}:{a.get('port', '')}"
        for a in state.alerts[-8:]
        if a.get("active")
    )
    risky = ", ".join(
        f"{s.get('host')}:{s.get('port')} ({s.get('risk')})"
        for s in state.services
        if s.get("risk")
    )
    posture = assess(state.services, state.devices, state.alerts)
    context = (
        f"equipos: {devices or 'ninguno'}\n"
        f"servicios abiertos: {services or 'ninguno'}\n"
        f"alertas activas: {alerts or 'ninguna'}\n"
        f"riesgos conocidos: {risky or 'ninguno'}\n"
        f"postura de seguridad: {posture.score}/100 ({posture.grade})"
    )
    return context[:MAX_CONTEXT_CHARS]
