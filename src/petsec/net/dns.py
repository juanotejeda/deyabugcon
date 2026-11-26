"""Resoluciones DNS y vigilancia de cambios."""

from __future__ import annotations

try:  # pragma: no cover - depende del entorno
    import dns.asyncresolver
    import dns.exception
    import dns.resolver

    DNS_AVAILABLE = True
except ImportError:  # pragma: no cover
    DNS_AVAILABLE = False


async def resolve(name: str, timeout: float = 3.0) -> list[str]:
    """Resuelve un nombre y devuelve las direcciones (vacío si falla)."""
    if not DNS_AVAILABLE:
        return []
    resolver = dns.asyncresolver.Resolver()
    resolver.lifetime = timeout
    try:
        answer = await resolver.resolve(name, "A")
    except (TimeoutError, dns.exception.DNSException, OSError):
        return []
    return sorted({r.address for r in answer})


async def watch_resolution(name: str, previous: list[str], timeout: float = 3.0) -> list[str]:
    """Devuelve las direcciones que cambiaron (altas y bajas) desde `previous`."""
    current = await resolve(name, timeout=timeout)
    changed: list[str] = []
    for addr in current:
        if addr not in previous:
            changed.append(f"+{addr}")
    for addr in previous:
        if addr not in current:
            changed.append(f"-{addr}")
    return changed


def parse_resolv_conf(path: str = "/etc/resolv.conf") -> list[str]:
    """Servidores DNS configurados en el sistema."""
    servers: list[str] = []
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                parts = line.split()
                if len(parts) >= 2 and parts[0] == "nameserver":
                    servers.append(parts[1])
    except OSError:
        return []
    return servers
