"""Diagnóstico de un host: ping con estadísticas, traceroute, DNS inverso y puertos.

Todo es local: ICMP con `ping`, camino con `traceroute` y DNS inverso con `dig`.
Cada parser es una función pura para poder testearlo sin red.
"""

from __future__ import annotations

import asyncio
import re
import shutil
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class PingStats:
    """Resultado de un ping con varios paquetes."""

    host: str
    sent: int = 0
    received: int = 0
    min_ms: float | None = None
    avg_ms: float | None = None
    max_ms: float | None = None
    loss_pct: float = 100.0

    @property
    def alive(self) -> bool:
        return self.received > 0


@dataclass(frozen=True)
class Hop:
    """Un salto del traceroute."""

    number: int
    ip: str | None
    rtt_ms: float | None


@dataclass
class HostReport:
    """Diagnóstico completo de un host."""

    host: str
    ping: PingStats | None = None
    hops: list[Hop] = field(default_factory=list)
    reverse_dns: str | None = None
    open_ports: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


_PING_RTT = re.compile(r"=\s*([\d.]+)/([\d.]+)/([\d.]+)")
_PING_LOSS = re.compile(r"(\d+)% packet loss")
_HOP = re.compile(r"^\s*(\d+)\s+(.*)$")


def parse_ping_output(host: str, output: str) -> PingStats:
    """Parsea la salida de `ping` (rtt y pérdida)."""
    sent = received = 0
    loss = re.search(r"(\d+) packets transmitted, (\d+) (?:packets )?received", output)
    if loss:
        sent = int(loss.group(1))
        received = int(loss.group(2))
    else:
        pct = _PING_LOSS.search(output)
        if pct:
            loss_pct = float(pct.group(1))
            received = 0
            sent = 0
            return PingStats(host=host, sent=sent, received=received, loss_pct=loss_pct)
    rtt = _PING_RTT.search(output)
    min_ms = avg_ms = max_ms = None
    if rtt:
        min_ms, avg_ms, max_ms = (float(value) for value in rtt.groups())
    loss_pct = 100.0 if not sent else round((sent - received) * 100 / sent, 1)
    return PingStats(
        host=host,
        sent=sent,
        received=received,
        min_ms=min_ms,
        avg_ms=avg_ms,
        max_ms=max_ms,
        loss_pct=loss_pct,
    )


def parse_traceroute(output: str) -> list[Hop]:
    """Parsea la salida de `traceroute -n`."""
    hops: list[Hop] = []
    for line in output.splitlines():
        line = line.strip()
        if not line or line.startswith("traceroute to"):
            continue
        match = _HOP.match(line)
        if not match:
            continue
        number = int(match.group(1))
        rest = match.group(2)
        times = [float(value) for value in re.findall(r"([\d.]+)\s*ms", rest)]
        address = None
        for token in rest.split():
            token = token.strip()
            if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", token):
                address = token
                break
        hops.append(
            Hop(
                number=number,
                ip=address,
                rtt_ms=round(sum(times) / len(times), 2) if times else None,
            )
        )
    return hops


async def _run(cmd: list[str], timeout: float) -> str:
    """Ejecuta un comando y devuelve stdout (vacío si no existe o falla)."""
    if not shutil.which(cmd[0]):
        return ""
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
    except (OSError, ValueError):
        return ""
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except TimeoutError:
        proc.kill()
        return ""
    return out.decode("utf-8", errors="replace")


async def ping_stats(host: str, count: int = 3, timeout: float = 1.0) -> PingStats:
    """Ping con latencia y pérdida (usa `ping`, sin root)."""
    output = await _run(["ping", "-c", str(count), "-W", "1", host], timeout=timeout * count + 3)
    if not output:
        return PingStats(host=host, sent=count, received=0, loss_pct=100.0)
    return parse_ping_output(host, output)


async def traceroute(host: str, max_hops: int = 8, timeout: float = 1.0) -> list[Hop]:
    """Camino hasta el host con `traceroute` (sin DNS: `-n`).

    Se prueba primero en modo ICMP (`-I`), que es el que responde en routers
    domésticos; si no devuelve ninguna IP se reintenta en modo UDP.
    """
    if not shutil.which("traceroute"):
        return []
    base = ["traceroute", "-n", "-w", "1", "-q", "1", "-m", str(max_hops)]
    for extra in (["-I"], []):
        output = await _run([*base, *extra, host], timeout=timeout * max_hops + 5)
        hops = parse_traceroute(output)
        if any(hop.ip for hop in hops):
            return hops
    return hops


async def reverse_dns(ip: str, timeout: float = 3.0) -> str | None:
    """Nombre del host (DNS inverso). None si no hay PTR."""
    if not shutil.which("dig"):
        return None
    output = await _run(["dig", "+short", "-x", ip], timeout=timeout)
    name = output.strip().splitlines()[0].strip() if output.strip() else ""
    return name or None


async def inspect(
    host: str,
    ports: list[int] | None = None,
    ping_count: int = 3,
    max_hops: int = 8,
) -> HostReport:
    """Diagnóstico completo de un host: ping, traceroute, DNS inverso y puertos."""
    report = HostReport(host=host)
    report.ping = await ping_stats(host, count=ping_count)
    report.hops = await traceroute(host, max_hops=max_hops)
    report.reverse_dns = await reverse_dns(host)
    if ports:
        from petsec.net.ports import scan_ports

        port_map = await scan_ports(host, ports)
        for port, state in sorted(port_map.items()):
            if state == "open":
                report.open_ports.append({"port": port, "state": state})
    if not report.hops:
        report.notes.append("traceroute no disponible o sin respuesta")
    if report.ping and not report.ping.alive:
        report.notes.append("el host no responde a ICMP (puede filtrar pings)")
    return report


def report_lines(report: HostReport) -> list[str]:
    """Líneas legibles del diagnóstico."""
    lines: list[str] = []
    ping = report.ping
    if ping:
        if ping.alive:
            latency = (
                f"min {ping.min_ms:.1f} ms · prom {ping.avg_ms:.1f} ms · max {ping.max_ms:.1f} ms"
                if ping.avg_ms is not None
                else "sin tiempos"
            )
            lines.append(
                f"ping: {ping.received}/{ping.sent} paquetes OK · {latency} · "
                f"pérdida {ping.loss_pct:.0f}%"
            )
        else:
            lines.append(f"ping: sin respuesta ({ping.loss_pct:.0f}% de pérdida)")
    if report.hops:
        lines.append(f"traceroute ({len(report.hops)} saltos):")
        for hop in report.hops:
            address = hop.ip or "*"
            rtt = f"{hop.rtt_ms:.2f} ms" if hop.rtt_ms is not None else "*"
            lines.append(f"  {hop.number:>2}  {address:<16} {rtt}")
    else:
        lines.append("traceroute: sin datos")
    lines.append(f"dns inverso: {report.reverse_dns or '(sin PTR)'}")
    if report.open_ports:
        open_ports = ", ".join(str(entry["port"]) for entry in report.open_ports)
        lines.append(f"puertos abiertos: {open_ports}")
    for note in report.notes:
        lines.append(f"nota: {note}")
    return lines
