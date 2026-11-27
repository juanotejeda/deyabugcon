"""Panel de log de eventos y panel de estado de la red."""

from __future__ import annotations

from rich.console import Group
from rich.table import Table
from rich.text import Text
from textual.containers import Vertical
from textual.widgets import RichLog, Static

from petsec.pet.posture import assess
from petsec.pet.state import PetState
from petsec.ui.theme import DANGER, DIM, OK, WARN, severity_style


class LogPanel(Vertical):
    """Log de eventos en vivo."""

    def __init__(self) -> None:
        super().__init__(id="log-panel")
        self._log: RichLog | None = None

    def compose(self):
        yield Static("Registro de eventos", classes="panel-title")
        self._log = RichLog(highlight=False, markup=True, wrap=True)
        yield self._log

    def log(self, message: str, severity: str = "info") -> None:
        if self._log is None:
            return
        color = severity_style(severity)
        self._log.write(Text(f"{message}", style=color))


class StatusPanel(Vertical):
    """Resumen de red, alertas activas y presupuesto de tokens."""

    def __init__(self, state: PetState) -> None:
        super().__init__(id="status-panel")
        self.state = state

    def compose(self):
        yield Static("Estado de la red")
        yield Static("", id="status-body")

    def refresh_state(
        self,
        state: PetState,
        ai_status: str = "",
        local: dict[str, str | None] | None = None,
        sweep: object | None = None,
    ) -> None:
        self.state = state
        body = self.query_one("#status-body", Static)
        table = Table(box=None, expand=True)
        table.add_column("Host")
        table.add_column("Pto", justify="right")
        table.add_column("Servicio")
        table.add_column("Estado")

        for service in state.services[:4]:
            color = OK if service.get("state") == "open" else DIM
            table.add_row(
                service.get("host", "?"),
                str(service.get("port", "?")),
                service.get("service", "?"),
                Text(service.get("state", "?"), style=color),
            )
        if not state.services:
            table.add_row("(sin servicios)", "", "", "")

        active_alerts = [a for a in state.alerts if a.get("active")]
        unapproved = state.unapproved_devices()
        posture = assess(state.services, state.devices, state.alerts)
        lines = [
            table,
        ]
        if local and local.get("ip"):
            lines.append(
                Text(
                    f"red local: {local.get('ip')} ({local.get('cidr')}) · {local.get('dev')}",
                    style=DIM,
                )
            )
        if sweep is not None and getattr(sweep, "scanned", 0):
            lines.append(
                Text(f"barrido ICMP: {sweep.summary}", style=DIM)  # type: ignore[attr-defined]
            )
        lines += [
            Text(
                f"postura: {posture.score}/100 · {posture.grade}",
                style=OK if posture.ok else (WARN if posture.score >= 60 else DANGER),
            ),
            Text(
                f"equipos: {len(state.devices)} · alertas activas: {len(active_alerts)}",
                style=DIM,
            ),
            Text(
                f"sin aprobar: {len(unapproved)} (tecla a)" if unapproved else "sin aprobar: 0",
                style=WARN if unapproved else DIM,
            ),
        ]
        for finding in posture.findings[:2]:
            lines.append(Text(f"−{finding.penalty} {finding.label}", style=WARN))
        for alert in active_alerts[:3]:
            style = DANGER if alert.get("severity") == "critical" else WARN
            lines.append(
                Text(
                    f"! {alert.get('kind')} {alert.get('host', '')}:{alert.get('port', '')}",
                    style=style,
                )
            )
        body.update(Group(*lines))
