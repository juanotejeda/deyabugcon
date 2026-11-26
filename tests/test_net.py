"""Tests de los módulos de red (sin tocar la LAN real)."""

from __future__ import annotations

import asyncio

from petsec.net import dns, services, watch
from petsec.net.discover import parse_ip_neigh, subnet_hosts
from petsec.net.ports import CLOSED, OPEN, parse_ports, probe_port, scan_ports
from petsec.net.tls import parse_cert_info

NEIGH_SAMPLE = """
192.168.1.1 dev wlan0 lladdr 74:24:9f:26:a8:a8 REACHABLE
fdaa:70be:62a1:10::1 dev wlan0 lladdr 74:24:9f:26:a8:a8 router STALE
fe80::7624:9fff:fe26:a8a8 dev wlan0 lladdr 74:24:9f:26:a8:a8 router REACHABLE
192.168.1.55 dev wlan0 lladdr aa:bb:cc:dd:ee:ff STALE
"""


def test_parse_ip_neigh_extracts_ipv4_entries() -> None:
    entries = parse_ip_neigh(NEIGH_SAMPLE)
    ips = [e.ip for e in entries]
    assert "192.168.1.1" in ips
    assert "192.168.1.55" in ips
    assert not any(":" in ip for ip in ips)


def test_parse_ip_neigh_extracts_mac_and_router_flag() -> None:
    entries = {e.ip: e for e in parse_ip_neigh(NEIGH_SAMPLE)}
    assert entries["192.168.1.1"].mac == "74:24:9f:26:a8:a8"
    assert entries["192.168.1.1"].dev == "wlan0"
    assert entries["192.168.1.1"].state == "REACHABLE"


def test_subnet_hosts_excludes_network_and_broadcast() -> None:
    hosts = subnet_hosts("192.168.1.0/29")
    assert hosts == [
        "192.168.1.1",
        "192.168.1.2",
        "192.168.1.3",
        "192.168.1.4",
        "192.168.1.5",
        "192.168.1.6",
    ]


def test_subnet_hosts_respects_limit() -> None:
    assert subnet_hosts("10.0.0.0/16", limit=32) == []


def test_parse_ports_supports_lists_and_ranges() -> None:
    assert parse_ports("22,80") == [22, 80]
    assert parse_ports("8000-8002") == [8000, 8001, 8002]
    assert parse_ports("bogus", default=(22, 443)) == [22, 443]


async def test_probe_open_and_closed_ports_on_localhost() -> None:
    server = await asyncio.start_server(lambda r, w: None, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    try:
        assert await probe_port("127.0.0.1", port, timeout=2.0) == OPEN
        assert await probe_port("127.0.0.1", 1, timeout=2.0) == CLOSED
    finally:
        server.close()
        await server.wait_closed()


async def test_scan_ports_returns_states_dict() -> None:
    server = await asyncio.start_server(lambda r, w: None, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    try:
        result = await scan_ports("127.0.0.1", [port, 1], timeout=2.0)
        assert result[port] == OPEN
        assert result[1] == CLOSED
    finally:
        server.close()
        await server.wait_closed()


def test_fingerprint_uses_port_and_banner() -> None:
    assert services.fingerprint(22) == "ssh"
    assert services.fingerprint(443) == "https"
    assert services.fingerprint(9999) == "unknown"
    assert services.fingerprint(22, "SSH-2.0-OpenSSH_9.6") == "ssh"


def test_risk_note_flags_dangerous_ports() -> None:
    assert services.risk_note(23) is not None
    assert services.risk_note(443) is None


def test_parse_cert_info_handles_garbage_without_crashing() -> None:
    info = parse_cert_info("host", 443, b"not-a-cert")
    assert info.host == "host"
    assert info.days_left == 0


def test_parse_resolv_conf_returns_list() -> None:
    assert isinstance(dns.parse_resolv_conf("/nonexistent/resolv.conf"), list)


def test_diff_reports_new_device_and_service_changes() -> None:
    devices = watch.Device(ip="192.168.1.9", mac="aa:bb:cc:dd:ee:ff")
    known_services = [{"host": "192.168.1.9", "port": 22, "service": "ssh"}]
    current_services = [{"host": "192.168.1.9", "port": 443, "service": "https"}]
    events = watch.diff([], [devices], known_services, current_services)
    kinds = {e["kind"] for e in events}
    assert "new_device" in kinds
    assert "service_down" in kinds
    assert "service_up" in kinds


def test_diff_without_changes_returns_no_events() -> None:
    devices = watch.Device(ip="192.168.1.9")
    services_list = [{"host": "192.168.1.9", "port": 22, "service": "ssh"}]
    events = watch.diff([{"ip": "192.168.1.9"}], [devices], services_list, services_list)
    assert events == []


async def test_demo_network_is_deterministic_and_does_not_touch_lan() -> None:
    devices, services_list = await watch.scan_network(demo=True)
    assert len(devices) == 5
    assert any(s["port"] == 22 for s in services_list)
    again, _ = await watch.scan_network(demo=True)
    assert [d.ip for d in again] == [d.ip for d in devices]
