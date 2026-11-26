"""Inspección de certificados TLS (vencimiento, emisor, cadena)."""

from __future__ import annotations

import asyncio
import contextlib
import os
import ssl
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime

CERT_WARNING_DAYS = 14


@dataclass
class CertInfo:
    """Datos útiles de un certificado TLS."""

    host: str
    port: int
    subject: str = ""
    issuer: str = ""
    not_before: str = ""
    not_after: str = ""
    days_left: int = 0
    self_signed: bool = False

    @property
    def expiring(self) -> bool:
        return self.days_left < CERT_WARNING_DAYS

    def to_dict(self) -> dict:
        return {
            "host": self.host,
            "port": self.port,
            "subject": self.subject,
            "issuer": self.issuer,
            "not_before": self.not_before,
            "not_after": self.not_after,
            "days_left": self.days_left,
            "self_signed": self.self_signed,
            "expiring": self.expiring,
        }


def _format_name(name) -> str:
    parts = []
    for attr in name:
        for key, value in attr:
            parts.append(f"{key}={value}")
    return ", ".join(parts)


def _days_left(not_after: str) -> int:
    try:
        expiry = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=UTC)
    except (ValueError, TypeError):
        return 0
    return int((expiry - datetime.now(UTC)).total_seconds() // 86400)


def parse_cert_info(host: str, port: int, der: bytes) -> CertInfo:
    """Interpreta un certificado DER en `CertInfo`."""
    info = CertInfo(host=host, port=port)
    try:
        pem = ssl.DER_cert_to_PEM_cert(der)
    except (ValueError, TypeError):
        return info
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".pem", delete=False) as fh:
            fh.write(pem)
            tmp_path = fh.name
        decoded = ssl._ssl._test_decode_cert(tmp_path)  # type: ignore[attr-defined]
    except (OSError, AttributeError, ValueError):
        return info
    finally:
        if tmp_path:
            with contextlib.suppress(OSError):
                os.unlink(tmp_path)
    info.subject = _format_name(decoded.get("subject", ()))
    info.issuer = _format_name(decoded.get("issuer", ()))
    info.not_before = decoded.get("notBefore", "")
    info.not_after = decoded.get("notAfter", "")
    info.days_left = _days_left(info.not_after)
    info.self_signed = bool(info.subject) and info.subject == info.issuer
    return info


async def inspect_cert(host: str, port: int = 443, timeout: float = 3.0) -> CertInfo | None:
    """Obtiene el certificado TLS de un host:port (sin validar la cadena)."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port, ssl=ctx, server_hostname=host),
            timeout=timeout,
        )
    except (TimeoutError, OSError, ssl.SSLError):
        return None
    der = None
    try:
        ssl_object = writer.get_extra_info("ssl_object")
        if ssl_object is not None:
            der = ssl_object.getpeercert(binary_form=True)
    except (ssl.SSLError, ValueError):
        der = None
    finally:
        writer.close()
        with contextlib.suppress(OSError):
            await writer.wait_closed()
    if not der:
        return None
    return parse_cert_info(host, port, der)
