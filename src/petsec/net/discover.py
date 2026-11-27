"""Inventario LAN: ruta por defecto, ping sweep y tabla de vecinos (`ip neigh`).

No requiere root ni scapy: se combina ICMP (opcional) con la tabla de vecinos
del kernel, que ya conoce las MACs de los equipos que respondieron.
"""

from __future__ import annotations

import asyncio
import ipaddress
import re
import shutil
import socket
import subprocess
from dataclasses import dataclass, field
from typing import Any


@dataclass
class NeighEntry:
    ip: str
    mac: str | None = None
    dev: str | None = None
    state: str = ""
    is_router: bool = False


@dataclass
class Device:
    ip: str
    mac: str | None = None
    hostname: str | None = None
    state: str = "unknown"
    first_seen: float = 0.0
    last_seen: float = 0.0
    is_new: bool = False
    vendor: str | None = None
    tags: list[str] = field(default_factory=list)
    #: True si es la máquina donde corre PetSec (no es un vecino).
    is_local: bool = False


def _run(cmd: list[str], timeout: float = 3.0) -> str:
    """Ejecuta un comando y devuelve stdout (vacío si falla)."""
    if not shutil.which(cmd[0]):
        return ""
    try:
        proc = subprocess.run(  # noqa: S603
            cmd, capture_output=True, text=True, timeout=timeout, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return proc.stdout


def default_interface() -> str | None:
    """Interfaz de la ruta por defecto (IPv4)."""
    out = _run(["ip", "-4", "route", "show", "default"])
    match = re.search(r"\bdev\s+(\S+)", out)
    return match.group(1) if match else None


def interface_cidr(dev: str | None = None) -> str | None:
    """CIDR IPv4 de la interfaz (por defecto, la de la ruta por defecto)."""
    dev = dev or default_interface()
    if not dev:
        return None
    out = _run(["ip", "-br", "-4", "addr", "show", "dev", dev])
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 3 and "/" in parts[2]:
            return parts[2]
    return None


def local_info(dev: str | None = None) -> dict[str, str | None]:
    """Datos de la máquina local: interfaz, IP y CIDR.

    Si no hay ruta por defecto (redes sin gateway) se cae a la primera interfaz
    IPv4 privada que esté arriba: si no, el escaneo se quedaría sin rango.
    """
    dev = dev or default_interface()
    if not dev:
        dev = _first_private_interface()
    if not dev:
        return {"dev": None, "ip": None, "cidr": None}
    cidr = interface_cidr(dev)
    ip = cidr.split("/")[0] if cidr else None
    return {"dev": dev, "ip": ip, "cidr": cidr}


def _first_private_interface() -> str | None:
    """Primera interfaz IPv4 privada y activa (fallback sin ruta por defecto)."""
    private = (
        ipaddress.ip_network("10.0.0.0/8"),
        ipaddress.ip_network("172.16.0.0/12"),
        ipaddress.ip_network("192.168.0.0/16"),
    )
    skip = ("lo", "docker", "veth", "br-", "virbr", "tun", "tap", "cni", "flannel", "zt")
    out = _run(["ip", "-br", "-4", "addr", "show"])
    for line in out.splitlines():
        parts = line.split()
        if len(parts) < 3 or "/" not in parts[2]:
            continue
        name = parts[0]
        if name == "lo" or name.startswith(skip):
            continue
        if "UP" not in line:
            continue
        try:
            net = ipaddress.ip_network(parts[2], strict=False)
        except ValueError:
            continue
        if any(net.subnet_of(block) for block in private):
            return name
    return None


def subnet_hosts(cidr: str, limit: int = 256) -> list[str]:
    """IPs del prefijo, excluendo red y broadcast."""
    net = ipaddress.ip_network(cidr, strict=False)
    if net.num_addresses > limit + 2:
        return []
    hosts = [str(h) for h in net.hosts()]
    return hosts[:limit]


def parse_ip_neigh(output: str) -> list[NeighEntry]:
    """Parsea `ip neigh show` (o `ip -br neigh`) en entradas IPv4."""
    entries: list[NeighEntry] = []
    for line in output.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        ip = parts[0]
        try:
            addr = ipaddress.ip_address(ip)
        except ValueError:
            continue
        if addr.version != 4:
            continue
        mac = None
        dev = None
        state = ""
        is_router = False
        for part in parts[1:]:
            if part == "lladdr" or part == "router":
                continue
            if part.startswith("dev:"):
                continue
            if re.fullmatch(r"[0-9a-fA-F]{2}(:[0-9a-fA-F]{2}){5}", part):
                mac = part
            elif part.startswith("dev"):
                continue
        for index, part in enumerate(parts):
            if part == "dev" and index + 1 < len(parts):
                dev = parts[index + 1]
            if part == "lladdr" and index + 1 < len(parts):
                mac = parts[index + 1]
            if part == "router":
                is_router = True
        states = [p for p in parts if p.isupper() and p.isalpha()]
        if states:
            state = states[-1]
        entries.append(NeighEntry(ip=ip, mac=mac, dev=dev, state=state, is_router=is_router))
    return entries


async def ping_host(host: str, timeout: float = 1.0) -> bool:
    """ICMP echo a un host (best effort)."""
    try:
        proc = await asyncio.create_subprocess_exec(
            "ping",
            "-c",
            "1",
            "-W",
            str(max(1, int(timeout))),
            host,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
    except (OSError, ValueError):
        return False
    try:
        await asyncio.wait_for(proc.wait(), timeout=timeout + 1.5)
    except TimeoutError:
        proc.kill()
        return False
    return proc.returncode == 0


def read_neighbors() -> list[NeighEntry]:
    """Lee la tabla de vecinos del kernel."""
    return parse_ip_neigh(_run(["ip", "neigh", "show"]))


@dataclass
class SweepStats:
    """Resultado visible del barrido ICMP."""

    scanned: int = 0
    responders: int = 0

    @property
    def summary(self) -> str:
        return f"{self.responders}/{self.scanned} IPs respondieron al ping"


async def discover(
    subnet: str | None = None,
    timeout: float = 1.0,
    ping: bool = True,
    concurrency: int = 64,
    stats: SweepStats | None = None,
) -> list[Device]:
    """Descubre equipos de la LAN: ping sweep + tabla de vecinos."""
    local = local_info()
    cidr = subnet or local.get("cidr")
    devices: dict[str, Device] = {}
    stats = stats if stats is not None else SweepStats()

    if cidr:
        hosts = subnet_hosts(cidr)
        stats.scanned = len(hosts)
        if ping and hosts:
            sem = asyncio.Semaphore(concurrency)

            async def worker(host: str) -> None:
                async with sem:
                    if await ping_host(host, timeout=timeout):
                        stats.responders += 1
                        devices[host] = Device(ip=host, state="up")

            await asyncio.gather(*(worker(h) for h in hosts))

    for entry in read_neighbors():
        if entry.state.upper() in {"FAILED", "INCOMPLETE"}:
            # La tabla de vecinos recuerda los intentos fallidos del propio sweep.
            continue
        device = devices.get(entry.ip)
        if device is None:
            device = Device(ip=entry.ip, state=entry.state.lower())
            devices[entry.ip] = device
        if entry.mac:
            device.mac = entry.mac
        if entry.state:
            device.state = entry.state.lower()

    local_ip = local.get("ip")
    if local_ip and local_ip in devices:
        devices[local_ip].is_local = True
        devices[local_ip].hostname = socket.gethostname()
        devices[local_ip].mac = devices[local_ip].mac or _local_mac(local.get("dev"))

    return sorted(devices.values(), key=lambda d: ipaddress.ip_address(d.ip))


def _local_mac(dev: str | None = None) -> str | None:
    """MAC de la interfaz local (si se puede leer)."""
    cmd = ["ip", "-br", "link", "show"]
    if dev:
        cmd = [*cmd, "dev", dev]
    out = _run(cmd)
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 3 and re.fullmatch(r"[0-9a-fA-F]{2}(:[0-9a-fA-F]{2}){5}", parts[2]):
            return parts[2]
    return None


def device_to_dict(device: Device, now: float) -> dict[str, Any]:
    return {
        "ip": device.ip,
        "mac": device.mac,
        "hostname": device.hostname,
        "vendor": device.vendor,
        "state": device.state,
        "is_local": device.is_local,
        "first_seen": device.first_seen or now,
        "last_seen": now,
    }
