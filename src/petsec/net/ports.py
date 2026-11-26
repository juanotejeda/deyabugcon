"""Escaneo TCP concurrente con límite de conexiones simultáneas."""

from __future__ import annotations

import asyncio
import contextlib

TOP_PORTS = (22, 53, 80, 443, 445, 3306, 5432, 6379, 8000, 8080, 8443, 9100)

OPEN = "open"
CLOSED = "closed"
FILTERED = "filtered"


async def probe_port(host: str, port: int, timeout: float = 1.5) -> str:
    """Estado de un puerto TCP: open / closed / filtered."""
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout=timeout
        )
    except TimeoutError:
        return FILTERED
    except (ConnectionRefusedError, OSError):
        return CLOSED
    writer.close()
    with contextlib.suppress(OSError):
        await writer.wait_closed()
    del reader
    return OPEN


async def scan_ports(
    host: str,
    ports: list[int] | tuple[int, ...] = TOP_PORTS,
    concurrency: int = 64,
    timeout: float = 1.5,
) -> dict[int, str]:
    """Escanea puertos de un host y devuelve `{puerto: estado}`."""
    sem = asyncio.Semaphore(max(1, concurrency))

    async def worker(port: int) -> tuple[int, str]:
        async with sem:
            return port, await probe_port(host, port, timeout=timeout)

    results = await asyncio.gather(*(worker(p) for p in ports))
    return {port: state for port, state in results}


async def scan_many(
    hosts: list[str],
    ports: list[int] | tuple[int, ...] = TOP_PORTS,
    concurrency: int = 64,
    timeout: float = 1.5,
) -> dict[str, dict[int, str]]:
    """Escanea varios hosts con un presupuesto global de conexiones."""
    sem = asyncio.Semaphore(max(1, concurrency))

    async def scan_host(host: str) -> tuple[str, dict[int, str]]:
        async with sem:
            return host, await scan_ports(host, ports, concurrency=concurrency, timeout=timeout)

    results = await asyncio.gather(*(scan_host(h) for h in hosts))
    return dict(results)


def parse_ports(spec: str | None, default: tuple[int, ...] = TOP_PORTS) -> list[int]:
    """Parsea `"22,80,8000-8010"` en una lista de puertos."""
    if not spec:
        return list(default)
    out: list[int] = []
    for chunk in spec.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "-" in chunk:
            start, _, end = chunk.partition("-")
            try:
                lo, hi = int(start), int(end)
            except ValueError:
                continue
            out.extend(range(lo, hi + 1))
        else:
            try:
                out.append(int(chunk))
            except ValueError:
                continue
    ports = sorted({p for p in out if 0 < p < 65536})
    return ports or list(default)
