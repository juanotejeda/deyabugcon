"""Banner grabbing y fingerprint de servicios por puerto."""

from __future__ import annotations

import asyncio
import contextlib

#: Puertos conocidos y su nombre tentativo de servicio.
KNOWN_SERVICES: dict[int, str] = {
    21: "ftp",
    22: "ssh",
    23: "telnet",
    25: "smtp",
    53: "dns",
    80: "http",
    110: "pop3",
    139: "netbios",
    143: "imap",
    443: "https",
    445: "smb",
    587: "smtp",
    993: "imaps",
    995: "pop3s",
    3306: "mysql",
    3389: "rdp",
    5432: "postgres",
    5900: "vnc",
    6379: "redis",
    8000: "http-alt",
    8080: "http-proxy",
    8443: "https-alt",
    9100: "printer",
    27017: "mongodb",
}

#: Puertos que exponen algo expuesto a la red sin cifrar.
RISKY_PORTS = {
    21: "FTP sin cifrar (credenciales en claro)",
    23: "Telnet sin cifrar",
    445: "SMB expuesto a la red",
    3306: "Base de datos accesible desde la red",
    5432: "PostgreSQL accesible desde la red",
    6379: "Redis sin autenticación (acceso total)",
    27017: "MongoDB sin autenticación",
}


async def grab_banner(host: str, port: int, timeout: float = 1.5) -> str | None:
    """Intenta leer un banner del servicio (solo lectura, sin payloads)."""
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout=timeout
        )
    except (TimeoutError, OSError):
        return None
    try:
        data = await asyncio.wait_for(reader.read(256), timeout=timeout)
    except (TimeoutError, OSError):
        data = b""
    finally:
        writer.close()
        with contextlib.suppress(OSError):
            await writer.wait_closed()
    text = data.decode("utf-8", errors="replace").strip()
    return text or None


def fingerprint(port: int, banner: str | None = None) -> str:
    """Nombre tentativo del servicio en un puerto."""
    banner = (banner or "").lower()
    if "ssh" in banner:
        return "ssh"
    if "http" in banner or "get /" in banner or "html" in banner:
        return "http"
    if banner.startswith("220") or "smtp" in banner:
        return "smtp"
    if banner.startswith("+ok") or "redis" in banner:
        return "redis"
    if "mysql" in banner:
        return "mysql"
    if "postgresql" in banner:
        return "postgres"
    return KNOWN_SERVICES.get(port, "unknown")


def risk_note(port: int) -> str | None:
    """Nota de riesgo para puertos sensibles."""
    return RISKY_PORTS.get(port)
