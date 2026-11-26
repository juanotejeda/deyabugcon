"""Estado de ánimo: derivado del estado real de la red y de la mascota."""

from __future__ import annotations

from dataclasses import dataclass, field

from petsec.pet.state import PetState


@dataclass
class NetSummary:
    """Resumen de la red usado para derivar el ánimo."""

    devices: int = 0
    open_services: int = 0
    critical_alerts: int = 0
    warnings: int = 0
    cert_expiring: int = 0
    down_services: int = 0
    new_devices: int = 0
    first_run: bool = False
    unapproved: int = 0
    extra: dict = field(default_factory=dict)

    @property
    def healthy(self) -> bool:
        return self.critical_alerts == 0 and self.down_services == 0


def derive_mood(pet: PetState, net: NetSummary) -> str:
    """Función pura: estado de ánimo a partir de la mascota y de la red."""
    if net.critical_alerts > 0 or net.down_services > 0:
        return "sick"
    if pet.energy < 15:
        return "asleep"
    new_devices = net.new_devices if not net.first_run else 0
    if net.unapproved:
        return "worried"
    if net.warnings > 0 or net.cert_expiring > 0 or new_devices > 0:
        return "worried"
    if pet.hunger < 25 or pet.energy < 40:
        return "ok"
    return "happy"


def mood_text(mood: str) -> str:
    return {
        "happy": "Contento: todo bajo control.",
        "ok": "Algo apagado: tiene hambre o está cansado.",
        "worried": "Preocupado: hay avisos en la red.",
        "sick": "Enfermo: un servicio se cayó.",
        "asleep": "Durmiendo: sin energía.",
    }.get(mood, "Estado desconocido.")
