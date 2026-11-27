"""Puntaje de postura de seguridad: métrica determinista sobre el estado real de la red.

La postura resume, en un número, lo que PetSec encontró: servicios con riesgo
conocido, equipos sin aprobar, certificados por vencer y servicios caídos. Es
puro (sin I/O) para poder testearlo y para poder mandarlo al cerebro IA.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

#: Puntos que resta cada tipo de hallazgo.
WEIGHTS: dict[str, int] = {
    "risky_service": 8,
    "unapproved_device": 12,
    "cert_expiring": 6,
    "cert_expired": 12,
    "service_down": 6,
}

#: Tope de puntos que puede aportar cada tipo (un solo equipo no hunde el score).
MAX_PER_KIND: dict[str, int] = {
    "risky_service": 24,
    "unapproved_device": 30,
    "cert_expiring": 18,
    "cert_expired": 18,
    "service_down": 20,
}

#: Escala de evaluación (mínimo de puntos, etiqueta).
GRADES: tuple[tuple[int, str], ...] = (
    (90, "óptima"),
    (75, "buena"),
    (60, "aceptable"),
    (40, "débil"),
    (0, "crítica"),
)


@dataclass(frozen=True)
class Finding:
    """Un tipo de hallazgo con su impacto en el puntaje."""

    code: str
    label: str
    count: int
    penalty: int
    detail: str = ""


@dataclass(frozen=True)
class Posture:
    """Puntaje de postura con los hallazgos que lo componen."""

    score: int
    grade: str
    findings: tuple[Finding, ...]

    @property
    def ok(self) -> bool:
        return self.score >= 75


def grade_for(score: int) -> str:
    """Etiqueta qualitative del puntaje."""
    for minimum, label in GRADES:
        if score >= minimum:
            return label
    return GRADES[-1][1]


def assess(
    services: list[dict[str, Any]],
    devices: list[dict[str, Any]],
    alerts: list[dict[str, Any]],
) -> Posture:
    """Calcula la postura a partir del estado real de la red."""
    risky = [s for s in services if s.get("risk")]
    unapproved = [d for d in devices if not d.get("approved", True)]
    active = [a for a in alerts if a.get("active", True)]
    certs = [a for a in active if a.get("kind") == "cert_expiring"]
    expiring = [a for a in certs if a.get("days_left", 0) >= 0]
    expired = [a for a in certs if a.get("days_left", 0) < 0]
    down = [a for a in active if a.get("kind") == "service_down"]

    findings: list[Finding] = []
    if risky:
        findings.append(
            Finding(
                "risky_service",
                "servicios con riesgo conocido",
                len(risky),
                min(len(risky) * WEIGHTS["risky_service"], MAX_PER_KIND["risky_service"]),
                ", ".join(f"{s.get('host')}:{s.get('port')}" for s in risky[:3]),
            )
        )
    if unapproved:
        findings.append(
            Finding(
                "unapproved_device",
                "equipos sin aprobar",
                len(unapproved),
                min(
                    len(unapproved) * WEIGHTS["unapproved_device"],
                    MAX_PER_KIND["unapproved_device"],
                ),
                ", ".join(str(d.get("ip")) for d in unapproved[:3]),
            )
        )
    if expiring:
        findings.append(
            Finding(
                "cert_expiring",
                "certificados por vencer",
                len(expiring),
                min(len(expiring) * WEIGHTS["cert_expiring"], MAX_PER_KIND["cert_expiring"]),
                ", ".join(f"{a.get('host')} ({a.get('days_left')}d)" for a in expiring[:3]),
            )
        )
    if expired:
        findings.append(
            Finding(
                "cert_expired",
                "certificados vencidos",
                len(expired),
                min(len(expired) * WEIGHTS["cert_expired"], MAX_PER_KIND["cert_expired"]),
                ", ".join(str(a.get("host")) for a in expired[:3]),
            )
        )
    if down:
        findings.append(
            Finding(
                "service_down",
                "servicios caídos",
                len(down),
                min(len(down) * WEIGHTS["service_down"], MAX_PER_KIND["service_down"]),
                ", ".join(f"{a.get('host', '?')}:{a.get('port', '?')}" for a in down[:3]),
            )
        )

    penalty = sum(f.penalty for f in findings)
    score = max(0, min(100, 100 - penalty))
    return Posture(score=score, grade=grade_for(score), findings=tuple(findings))


def posture_lines(posture: Posture, limit: int = 3) -> list[str]:
    """Líneas legibles para la TUI y la CLI."""
    lines = [f"postura: {posture.score}/100 ({posture.grade})"]
    for finding in posture.findings[:limit]:
        lines.append(f"  −{finding.penalty} {finding.label}: {finding.count} ({finding.detail})")
    return lines
