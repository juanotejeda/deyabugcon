"""Tests del diagnóstico de host: parsers de ping y traceroute, y el reporte."""

from __future__ import annotations

from petsec.net.diagnose import (
    HostReport,
    PingStats,
    parse_ping_output,
    parse_traceroute,
    report_lines,
)

PING_OK = """
PING 192.168.1.1 (192.168.1.1) 56(84) bytes of data.
64 bytes from 192.168.1.1: icmp_seq=1 ttl=64 time=5.18 ms

--- 192.168.1.1 ping statistics ---
3 packets transmitted, 3 received, 0% packet loss, time 2003ms
rtt min/avg/max/mdev = 4.512/5.301/5.418/0.412 ms
"""

PING_LOSS = """
--- 10.0.0.9 ping statistics ---
3 packets transmitted, 0 received, 100% packet loss, time 2049ms
"""

TRACEROUTE = """traceroute to 8.8.8.8 (8.8.8.8), 8 hops max, 60 byte packets
 1  192.168.1.1      2.130 ms  2.011 ms  2.044 ms
 2  100.64.0.1      41.920 ms 41.880 ms 41.902 ms
 3  * * *
 4  74.245.145.12   41.920 ms 41.900 ms 41.910 ms
"""


def test_parse_ping_output_reads_latency_and_loss() -> None:
    stats = parse_ping_output("192.168.1.1", PING_OK)
    assert stats.received == 3
    assert stats.sent == 3
    assert stats.loss_pct == 0.0
    assert stats.avg_ms == 5.301
    assert stats.min_ms == 4.512
    assert stats.max_ms == 5.418
    assert stats.alive is True


def test_parse_ping_output_detects_total_loss() -> None:
    stats = parse_ping_output("10.0.0.9", PING_LOSS)
    assert stats.alive is False
    assert stats.loss_pct == 100.0


def test_parse_traceroute_reads_hops_addresses_and_times() -> None:
    hops = parse_traceroute(TRACEROUTE)
    assert [hop.number for hop in hops] == [1, 2, 3, 4]
    assert hops[0].ip == "192.168.1.1"
    assert hops[0].rtt_ms == 2.06
    assert hops[2].ip is None
    assert hops[2].rtt_ms is None


def test_parse_traceroute_ignores_header() -> None:
    hops = parse_traceroute("traceroute to x (x), 8 hops max, 60 byte packets\n")
    assert hops == []


def test_report_lines_cover_ping_trace_and_dns() -> None:
    report = HostReport(host="8.8.8.8")
    report.ping = PingStats(host="8.8.8.8", sent=3, received=3, min_ms=1.0, avg_ms=2.0, max_ms=3.0)
    report.hops = parse_traceroute(TRACEROUTE)
    report.reverse_dns = "dns.google"
    lines = report_lines(report)
    text = "\n".join(lines)
    assert "ping:" in text
    assert "traceroute" in text
    assert "192.168.1.1" in text
    assert "dns.google" in text


def test_report_lines_note_when_ping_is_filtered() -> None:
    report = HostReport(host="10.0.0.9")
    report.ping = PingStats(host="10.0.0.9", sent=3, received=0, loss_pct=100.0)
    report.notes.append("el host no responde a ICMP (puede filtrar pings)")
    text = "\n".join(report_lines(report))
    assert "sin respuesta" in text
    assert "filtrar pings" in text
