"""Semilla de red ficticia para el modo demo (no toca la LAN real)."""

from __future__ import annotations

import time
from typing import Any

from petsec.net.discover import Device

_FAKE_DEVICES = (
    ("192.168.7.1", "aa:bb:cc:dd:ee:01", "gateway.local", "openwrt"),
    ("192.168.7.10", "aa:bb:cc:dd:ee:02", "notebook-ana", "apple"),
    ("192.168.7.11", "aa:bb:cc:dd:ee:03", "iphone-juano", "apple"),
    ("192.168.7.20", "aa:bb:cc:dd:ee:04", "nas-casa", "synology"),
    ("192.168.7.30", "aa:bb:cc:dd:ee:05", "tv-sala", "samsung"),
)

_FAKE_SERVICES = (
    ("192.168.7.1", 80, "http"),
    ("192.168.7.1", 443, "https"),
    ("192.168.7.10", 22, "ssh"),
    ("192.168.7.11", 443, "https"),
    ("192.168.7.20", 22, "ssh"),
    ("192.168.7.20", 445, "smb"),
    ("192.168.7.20", 3306, "mysql"),
    ("192.168.7.30", 8000, "http-alt"),
)

#: Guion del replay de demo: (segundo, evento).
SCRIPTED_TIMELINE: tuple[tuple[float, dict[str, Any]], ...] = (
    (
        6.0,
        {
            "kind": "new_device",
            "ip": "192.168.7.42",
            "mac": "aa:bb:cc:dd:ee:42",
            "severity": "medium",
        },
    ),
    (
        12.0,
        {
            "kind": "service_down",
            "host": "192.168.7.20",
            "port": 443,
            "service": "https",
            "severity": "critical",
        },
    ),
    (
        22.0,
        {
            "kind": "cert_expiring",
            "host": "192.168.7.11",
            "port": 443,
            "days_left": 6,
            "issuer": "Let's Encrypt",
            "severity": "medium",
        },
    ),
    (
        30.0,
        {
            "kind": "service_up",
            "host": "192.168.7.20",
            "port": 443,
            "service": "https",
            "severity": "info",
        },
    ),
)


def fake_network() -> tuple[list[Device], list[dict[str, Any]]]:
    """Red ficticia determinista."""
    now = time.time()
    devices = [
        Device(
            ip=ip,
            mac=mac,
            hostname=host,
            vendor=vendor,
            state="up",
            first_seen=now,
            last_seen=now,
        )
        for ip, mac, host, vendor in _FAKE_DEVICES
    ]
    services = [
        {
            "host": host,
            "port": port,
            "state": "open",
            "service": service,
            "banner": "",
            "risk": "MySQL accesible desde la red" if port == 3306 else None,
        }
        for host, port, service in _FAKE_SERVICES
    ]
    return devices, services


def scripted_events(elapsed: float) -> list[dict[str, Any]]:
    """Eventos del guion que ya pudieron ocurrir según el tiempo transcurrido."""
    return [event for at, event in SCRIPTED_TIMELINE if elapsed >= at]
