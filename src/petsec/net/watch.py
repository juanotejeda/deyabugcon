"""Ciclo autónomo: descubrimiento, escaneo, diff y alertas.

La IA solo se invoca cuando el ciclo detecta cambios: el monitoreo de red nunca
depende de que el proxy esté disponible.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any

from petsec.net import demo as demo_seed
from petsec.net import dns as dns_mod
from petsec.net.discover import Device, SweepStats, discover, local_info
from petsec.net.ports import OPEN, TOP_PORTS, scan_many
from petsec.net.services import fingerprint, grab_banner, risk_note
from petsec.net.tls import inspect_cert


@dataclass
class CycleResult:
    """Resultado de un ciclo de vigilancia."""

    devices: list[Device] = field(default_factory=list)
    services: list[dict[str, Any]] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)
    changed: bool = False
    scanned_at: float = field(default_factory=time.time)
    #: Resultado visible del barrido ICMP ("9/254 IPs respondieron al ping").
    sweep: SweepStats = field(default_factory=SweepStats)
    #: Datos de la máquina donde corre PetSec.
    local: dict[str, str | None] = field(default_factory=dict)


def _service_key(service: dict[str, Any]) -> str:
    return f"{service['host']}:{service['port']}"


async def scan_network(
    subnet: str | None = None,
    ports: list[int] | None = None,
    demo: bool = False,
    concurrency: int = 64,
    timeout: float = 1.5,
    with_banner: bool = True,
    stats: SweepStats | None = None,
) -> tuple[list[Device], list[dict[str, Any]]]:
    """Descubre equipos y escanea sus puertos. En modo demo no toca la red real."""
    ports = list(ports or TOP_PORTS)
    if demo:
        return demo_seed.fake_network()

    devices = await discover(subnet=subnet, timeout=1.0, concurrency=concurrency, stats=stats)
    if not devices:
        return [], []
    hosts = [d.ip for d in devices]
    results = await scan_many(hosts, ports, concurrency=concurrency, timeout=timeout)

    services: list[dict[str, Any]] = []
    for host, port_map in results.items():
        for port, state in sorted(port_map.items()):
            if state != OPEN:
                continue
            banner = None
            service = fingerprint(port)
            if with_banner:
                banner = await grab_banner(host, port, timeout=timeout)
                service = fingerprint(port, banner)
            services.append(
                {
                    "host": host,
                    "port": port,
                    "state": state,
                    "service": service,
                    "banner": (banner or "")[:120],
                    "risk": risk_note(port),
                }
            )
    return devices, services


def diff(
    known_devices: list[dict[str, Any]],
    devices: list[Device],
    known_services: list[dict[str, Any]],
    services: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Compara el estado actual con el previo y devuelve los eventos."""
    events: list[dict[str, Any]] = []
    known_ips = {d.get("ip") for d in known_devices}
    known_service_keys = {_service_key(s) for s in known_services}
    current_service_keys = {_service_key(s) for s in services}

    first_discovery = not known_ips
    for device in devices:
        if device.is_local:
            # La máquina donde corre PetSec no es un vecino nuevo.
            continue
        if device.ip not in known_ips:
            events.append(
                {
                    "kind": "new_device",
                    "ip": device.ip,
                    "mac": device.mac,
                    # El primer inventario no es una alerta: es el estado inicial.
                    "severity": "info" if first_discovery else "medium",
                }
            )

    first_run = not known_service_keys
    for service in services:
        key = _service_key(service)
        if key not in known_service_keys:
            events.append(
                {
                    "kind": "service_found" if first_run else "service_up",
                    "host": service["host"],
                    "port": service["port"],
                    "service": service["service"],
                    "severity": "info",
                }
            )

    for service in known_services:
        key = _service_key(service)
        if key not in current_service_keys:
            events.append(
                {
                    "kind": "service_down",
                    "host": service["host"],
                    "port": service["port"],
                    "service": service.get("service", "unknown"),
                    "severity": "critical",
                }
            )
    return events


async def check_certificates(
    services: list[dict[str, Any]], timeout: float = 3.0
) -> list[dict[str, Any]]:
    """Revisa certificados TLS de los servicios https y avisa si vencen."""
    events: list[dict[str, Any]] = []
    targets = [s for s in services if s["port"] in (443, 8443, 9443)]
    if not targets:
        return events

    async def inspect(service: dict[str, Any]) -> dict[str, Any] | None:
        try:
            return await inspect_cert(service["host"], service["port"], timeout=timeout)
        except Exception:  # noqa: BLE001 - un cert inaccesible no es una alerta
            return None

    infos = await asyncio.gather(*(inspect(s) for s in targets))
    for service, info in zip(targets, infos, strict=True):
        if info is None or not info.expiring:
            continue
        events.append(
            {
                "kind": "cert_expiring",
                "host": service["host"],
                "port": service["port"],
                "days_left": info.days_left,
                "issuer": info.issuer,
                "severity": "medium" if info.days_left >= 0 else "critical",
            }
        )
    return events


async def check_dns(
    names: list[str], known: dict[str, list[str]] | None = None
) -> list[dict[str, Any]]:
    """Vigila resoluciones DNS y avisa si cambian."""
    events: list[dict[str, Any]] = []
    known = known or {}
    for name in names:
        current = await dns_mod.resolve(name)
        previous = known.get(name, [])
        for addr in current:
            if addr not in previous:
                events.append(
                    {
                        "kind": "dns_changed",
                        "name": name,
                        "change": f"+{addr}",
                        "severity": "low",
                    }
                )
        for addr in previous:
            if addr not in current:
                events.append(
                    {
                        "kind": "dns_changed",
                        "name": name,
                        "change": f"-{addr}",
                        "severity": "medium",
                    }
                )
    return events


async def run_cycle(
    known_devices: list[dict[str, Any]] | None = None,
    known_services: list[dict[str, Any]] | None = None,
    subnet: str | None = None,
    ports: list[int] | None = None,
    demo: bool = False,
    concurrency: int = 64,
    dns_names: list[str] | None = None,
    known_dns: dict[str, list[str]] | None = None,
) -> CycleResult:
    """Ejecuta un ciclo completo y devuelve dispositivos, servicios y eventos."""
    stats = SweepStats()
    devices, services = await scan_network(
        subnet=subnet, ports=ports, demo=demo, concurrency=concurrency, stats=stats
    )
    events = diff(known_devices or [], devices, known_services or [], services)
    if not demo:
        events += await check_certificates(services)
        events += await check_dns(list(dns_names or []), known_dns)
    if demo and not known_devices:
        # El guion del modo demo dispara sus eventos en el primer ciclo.
        events += demo_seed.scripted_events(0.0)
    return CycleResult(
        devices=devices,
        services=services,
        events=events,
        changed=bool(events),
        sweep=stats,
        local=local_info(),
    )


async def run_forever(
    state,
    brain=None,
    interval: float = 60.0,
    demo: bool = False,
    on_cycle=None,
) -> None:
    """Ciclo autónomo infinito: llama a `on_cycle` con cada `CycleResult`."""
    while True:
        result = await run_cycle(
            known_devices=state.devices,
            known_services=state.services,
            demo=demo,
        )
        if on_cycle is not None:
            await on_cycle(state, result)
        if brain is not None and result.changed:
            await brain.explain_events(result.events)
        await asyncio.sleep(interval)
