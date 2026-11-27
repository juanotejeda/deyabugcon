"""App Textual de PetSec: dashboard, ciclo autónomo y chat."""

from __future__ import annotations

import contextlib
import os
import time

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Footer, Header, Static

from petsec.net import demo as demo_seed
from petsec.net import dns as dns_mod
from petsec.net import watch as watch_mod
from petsec.net.ports import parse_ports
from petsec.pet import xp as xp_mod
from petsec.pet.brain import Brain, Budget
from petsec.pet.context import snapshot_context
from petsec.pet.moods import NetSummary, derive_mood, mood_text
from petsec.pet.state import PetState
from petsec.pet.trend import record_cycle
from petsec.store import audit
from petsec.store.jsonstore import default_state_path
from petsec.ui.screens import (
    ApproveScreen,
    ConfirmScreen,
    HelpScreen,
    HistoryScreen,
    OnboardingScreen,
)
from petsec.ui.theme import APP_CSS
from petsec.ui.widgets.chat import ChatPanel
from petsec.ui.widgets.panels import LogPanel, StatusPanel
from petsec.ui.widgets.pet import PetPanel

DEFAULT_INTERVAL = 60.0


def _cycle_diff_text(events: list[dict]) -> str:
    """Resumen legible de los eventos del ciclo para el cerebro."""
    if not events:
        return "(sin cambios)"
    counts: dict[str, int] = {}
    for event in events:
        kind = str(event.get("kind", "?"))
        counts[kind] = counts.get(kind, 0) + 1
    return ", ".join(f"{kind}×{count}" for kind, count in sorted(counts.items()))


def _device_entry(device, now: float) -> dict:
    """Normaliza un equipo (Device o dict) al formato del estado."""
    if isinstance(device, dict):
        return {
            "ip": device.get("ip"),
            "mac": device.get("mac"),
            "hostname": device.get("hostname"),
            "state": device.get("state", "unknown"),
            "first_seen": device.get("first_seen") or now,
            "last_seen": now,
        }
    return {
        "ip": device.ip,
        "mac": device.mac,
        "hostname": device.hostname,
        "state": device.state,
        "first_seen": device.first_seen or now,
        "last_seen": now,
    }


class PetSecApp(App):
    """Dashboard de PetSec."""

    CSS = APP_CSS
    TITLE = "PetSec"
    SUB_TITLE = "tamagotchi de seguridad de red"

    BINDINGS = [
        ("q", "quit", "Salir"),
        ("s", "scan", "Scan"),
        ("c", "focus_chat", "Chat"),
        ("r", "cycle", "Ciclo"),
        ("p", "pause", "Pausa"),
        ("d", "refresh", "Refrescar"),
        ("l", "history", "Historial"),
        ("x", "clear_alerts", "Limpiar"),
        ("a", "approve", "Aprobar"),
        ("e", "report", "Reporte"),
        ("f", "feed", "Comer"),
        ("w", "toggle_chat", "Chat+"),
        ("h", "focus_chat_log", "Hist"),
        ("?", "help", "Ayuda"),
    ]

    def __init__(
        self, state: PetState | None = None, brain: Brain | None = None, demo: bool = False
    ) -> None:
        super().__init__()
        self.state = state or PetState()
        if brain is not None:
            self.brain = brain
        else:
            self.brain = Brain(
                budget=Budget(self.state.spend),
                enabled=bool(self.state.config.get("ai_enabled", True)),
            )
        self.demo = demo or os.environ.get("PETSEC_DEMO") == "1"
        if self.state.path is None:
            self.state.path = default_state_path(demo=self.demo)
        self.paused = False
        self._cycle_lock = False
        self._demo_elapsed = 0.0
        self._demo_fired: set[str] = set()
        self._ports = parse_ports(os.environ.get("PETSEC_PORTS"))
        self._local: dict[str, str | None] = {}
        self._sweep = None
        self._last_events: list[dict] = []

    # -- layout ----------------------------------------------------------
    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal():
            yield PetPanel(self.state)
            with Vertical(id="side-panel"):
                yield LogPanel()
                yield StatusPanel(self.state)
        yield ChatPanel()
        yield Static("", id="status-bar")
        yield Footer()

    def on_mount(self) -> None:
        env_interval = os.environ.get("PETSEC_INTERVAL")
        self._interval = float(env_interval or self.state.config.get("interval", DEFAULT_INTERVAL))
        self._ports = parse_ports(os.environ.get("PETSEC_PORTS"))
        self.state.sync_evolution()
        self._timer = self.set_interval(self._interval, self._auto_cycle)
        if self.demo:
            self._demo_timer = self.set_interval(5.0, self._demo_tick)
        self._refresh_ui()
        self.log_event(f"PetSec despertando. Intervalo de ciclo: {self._interval:.0f}s")
        if not self.state.config.get("onboarded") and not self.demo:
            self.push_screen(OnboardingScreen(on_finish=self._apply_onboarding))
        if self.brain.available:
            self.log_event(f"Cerebro conectado: {self.brain.model}")
        else:
            self.log_event("Cerebro IA no disponible: sigo vigilando en modo silencioso.")
        self.run_worker(self._initial_cycle(), exclusive=False)

    # -- ciclo -----------------------------------------------------------
    async def _initial_cycle(self) -> None:
        await self._cycle()

    def _demo_tick(self) -> None:
        """Avanza el guion del modo demo: dispara los eventos cronometrados."""
        self._demo_elapsed += 5.0
        for event in demo_seed.scripted_events(self._demo_elapsed):
            key = f"{event.get('kind')}:{event.get('host', event.get('ip'))}:{event.get('port')}"
            if key in self._demo_fired:
                continue
            self._demo_fired.add(key)
            result = watch_mod.CycleResult(
                devices=list(self.state.devices),
                services=list(self.state.services),
                events=[event],
                changed=True,
            )
            self.run_worker(self._apply(result), exclusive=False)

    async def _auto_cycle(self) -> None:
        if not self.paused:
            await self._cycle()

    async def _cycle(self) -> None:
        if self._cycle_lock:
            return
        self._cycle_lock = True
        try:
            result = await watch_mod.run_cycle(
                known_devices=self.state.devices,
                known_services=self.state.services,
                ports=self._ports,
                demo=self.demo,
                dns_names=list(self.state.config.get("dns_names", [])),
                known_dns=dict(self.state.config.get("dns_resolutions", {})),
            )
            await self._apply(result)
        except Exception as exc:  # noqa: BLE001 - el monitoreo nunca se cae
            self.log_event(f"Error en el ciclo: {type(exc).__name__}: {exc}", "critical")
        finally:
            self._cycle_lock = False

    async def _apply(self, result: watch_mod.CycleResult) -> None:
        now = time.time()
        self._local = result.local or {}
        self._sweep = result.sweep
        self._last_events = list(result.events)
        if result.sweep.scanned:
            self.log_event(f"Barrido ICMP: {result.sweep.summary}.")
        known = {d.get("ip") for d in self.state.devices}
        if result.devices:
            approved = {d.get("ip"): d.get("approved", True) for d in self.state.devices}
            self.state.devices = [_device_entry(d, now) for d in result.devices]
            for device in self.state.devices:
                device["approved"] = approved.get(device["ip"], False)
        if result.services:
            self.state.services = list(result.services)
        for event in result.events:
            record = audit.record({"kind": event.get("kind"), **event}, demo=self.demo)
            if event.get("kind") == "service_up":
                self._resolve_alert(event)
            severity = event.get("severity", "info")
            # El inventario inicial (severidad info) queda en el historial, pero no
            # cuenta como alerta activa: una red sana no debe mostrar alarms.
            is_alert = severity in ("medium", "critical")
            self.state.alerts.append(
                {
                    "id": record["id"],
                    "kind": event.get("kind"),
                    "host": event.get("host", event.get("ip", "")),
                    "port": event.get("port"),
                    "severity": severity,
                    "created_at": record["at"],
                    "active": is_alert,
                    "explanation": "",
                }
            )
            self.log_event(self._event_text(event), severity)

        self._update_mood(result, first_run=not known)
        self._award_xp(result, known)
        self._unlock_achievements()
        await self._explain(result)
        self.state.cycles = record_cycle(
            self.state.cycles,
            devices=len(result.devices),
            services=len(result.services),
            alerts=sum(1 for a in self.state.alerts if a.get("active")),
            at=time.time(),
        )
        self.state.eat(0.5 * len(result.services))
        self.state.spend = self.brain.budget.to_dict()
        for name in self.state.config.get("dns_names", []):
            resolutions = await dns_mod.resolve(name)
            self.state.config.setdefault("dns_resolutions", {})[name] = resolutions
        self.state.save()
        self._refresh_ui()

    def _event_text(self, event: dict) -> str:
        kind = event.get("kind")
        if kind == "new_device":
            mac = event.get("mac") or "MAC desconocida"
            return f"Nuevo equipo en la red: {event.get('ip')} ({mac})"
        if kind == "service_down":
            return (
                f"Servicio caído: {event.get('host')}:{event.get('port')} ({event.get('service')})"
            )
        if kind == "service_up":
            return f"Servicio recuperado: {event.get('host')}:{event.get('port')}"
        if kind == "service_found":
            service = event.get("service", "?")
            return f"Detectado: {event.get('host')}:{event.get('port')} ({service})"
        if kind == "cert_expiring":
            return f"Certificado por vencer en {event.get('days_left')} días: {event.get('host')}"
        return f"Evento {kind}: {event}"

    def _update_mood(self, result: watch_mod.CycleResult, first_run: bool = False) -> None:
        summary = NetSummary(
            devices=len(result.devices),
            open_services=len(result.services),
            critical_alerts=sum(1 for e in result.events if e.get("severity") == "critical"),
            warnings=sum(1 for e in result.events if e.get("severity") == "medium"),
            cert_expiring=sum(1 for e in result.events if e.get("kind") == "cert_expiring"),
            down_services=sum(1 for e in result.events if e.get("kind") == "service_down"),
            new_devices=sum(1 for e in result.events if e.get("kind") == "new_device"),
            first_run=first_run,
            unapproved=len(self.state.unapproved_devices()),
        )
        self.state.mood = derive_mood(self.state, summary)
        self.log_event(
            mood_text(self.state.mood), "info" if self.state.mood == "happy" else "medium"
        )

    def _award_xp(self, result: watch_mod.CycleResult, known_ips: set[str]) -> None:
        gain = xp_mod.XP_REWARDS["cycle"]
        for event in result.events:
            gain += xp_mod.XP_REWARDS.get(event.get("kind", ""), 0)
        if self.demo:
            # En la demo el nivel tiene que subir a tiempo para ver la evolución.
            gain *= 2
        old_level = self.state.level
        old_form = self.state.form
        self.state.xp += gain
        new_form = self.state.sync_evolution()
        if self.state.level > old_level:
            self.log_event(
                f"¡Nivel {self.state.level}! Tu mascota ahora es "
                f"{xp_mod.form_title(self.state.form)}.",
                "info",
            )
            audit.record(
                {"kind": "level_up", "level": self.state.level, "form": self.state.form},
                demo=self.demo,
            )
        if new_form:
            message = xp_mod.evolution_message(old_form, new_form)
            self.log_event(message, "info")
            audit.record({"kind": "evolution", "from": old_form, "to": new_form}, demo=self.demo)

    async def _explain(self, result: watch_mod.CycleResult) -> None:
        """El cerebro analiza el ciclo: qué cambió y si hay que mirar algo."""
        chat = self.query_one(ChatPanel)
        for event in result.events:
            if event.get("kind") == "new_device":
                mac = event.get("mac") or "MAC desconocida"
                chat.show_system(
                    f"Nuevo equipo detectado: {event.get('ip')} ({mac}) — sin aprobar (tecla a)"
                )
        if not result.events or not self.brain.available:
            return
        context = self._context_snapshot()
        try:
            text = await self.brain.analyze_cycle(
                _cycle_diff_text(result.events), result.events, context=context
            )
        except Exception as exc:  # noqa: BLE001 - la IA nunca debe cortar el ciclo
            self.log_event(f"El cerebro falló: {type(exc).__name__}", "medium")
            return
        if not text:
            self.log_event("El cerebro no pudo analizar el ciclo (sigo vigilando).", "medium")
            return
        self.log_event(f"Cerebro: {text}")
        chat.show_bot(text)
        for alert in self.state.alerts[-len(result.events) :]:
            alert["explanation"] = text
        self.state.xp += xp_mod.XP_REWARDS["explanation"]
        self.state.record_path_action("explanation")

    def _apply_onboarding(self, name: str, interval: float, ai_enabled: bool) -> None:
        """Aplica lo que el usuario respondió en el onboarding."""
        self.state.name = name
        self.state.config["interval"] = interval
        self.state.config["ai_enabled"] = ai_enabled
        self.state.config["onboarded"] = True
        self.state.save()
        self._interval = interval
        self.log_event(f"Listo: {name} va a vigilar la red cada {interval:.0f}s.")
        audit.record({"kind": "onboarding", "name": name, "interval": interval}, demo=self.demo)

    def action_feed(self) -> None:
        """Alimenta a la mascota (le sube el ánimo y el hambre)."""
        before = self.state.hunger
        self.state.feed(20.0)
        self.state.energy = min(100.0, self.state.energy + 5.0)
        self.state.save()
        audit.record({"kind": "fed", "hunger": self.state.hunger}, demo=self.demo)
        self.log_event(f"Ñam: la mascota comió (hambre {before:.0f} → {self.state.hunger:.0f}).")
        self._refresh_ui()

    def action_report(self) -> None:
        """Pide al cerebro un reporte ejecutivo de la red."""
        chat = self.query_one(ChatPanel)
        chat.show_user("Dame el reporte diario de la red.")
        self.run_worker(self._daily_report(), exclusive=False)

    async def _daily_report(self) -> None:
        chat = self.query_one(ChatPanel)
        if not self.brain.available:
            chat.show_system("El cerebro IA no está disponible.")
            return
        try:
            report = await self.brain.daily_report(context=self._context_snapshot())
        except Exception as exc:  # noqa: BLE001
            chat.show_system(f"No pude generar el reporte: {type(exc).__name__}")
            return
        chat.show_bot(report or "No pude generar el reporte.")
        self.state.record_path_action("report")
        self.state.save()

    def action_approve(self) -> None:
        """Muestra los equipos nuevos pendientes de aprobación."""
        pending = self.state.unapproved_devices()
        self.push_screen(ApproveScreen(pending, on_approve=self._approve_device))

    def _approve_device(self, ip: str) -> None:
        if self.state.approve_device(ip):
            self.state.save()
            self.state.record_path_action("approve")
            audit.record({"kind": "device_approved", "ip": ip}, demo=self.demo)
            self.log_event(f"Equipo aprobado: {ip}")
            self._refresh_ui()

    def action_clear_alerts(self) -> None:
        """Descarta las alertas activas (pide confirmación)."""
        active = [a for a in self.state.alerts if a.get("active")]
        if not active:
            self.log_event("No hay alertas activas para descartar.")
            return
        self.push_screen(
            ConfirmScreen(
                f"¿Descartar {len(active)} alerta(s) activa(s)?",
                on_confirm=self._clear_alerts,
            )
        )

    def _clear_alerts(self) -> None:
        for alert in self.state.alerts:
            alert["active"] = False
        self.state.save()
        audit.record({"kind": "alerts_cleared"}, demo=self.demo)
        self.log_event("Alertas descartadas.")
        self._refresh_ui()

    def _resolve_alert(self, event: dict) -> None:
        """Cierra la alerta de caída del servicio que acaba de volver."""
        for alert in self.state.alerts:
            if (
                alert.get("kind") == "service_down"
                and alert.get("active")
                and alert.get("host") == event.get("host")
                and alert.get("port") == event.get("port")
            ):
                alert["active"] = False
                audit.record(
                    {
                        "kind": "service_recovered",
                        "host": event.get("host"),
                        "port": event.get("port"),
                    }
                )
                self.log_event(f"Recuperado: {event.get('host')}:{event.get('port')}", "info")

    def _stats(self) -> dict:
        """Estadísticas para evaluar los logros."""
        kinds = [a.get("kind") for a in self.state.alerts]
        real_alerts = [a for a in self.state.alerts if a.get("severity") in ("medium", "critical")]
        return {
            "alerts": len(real_alerts),
            "devices": len(self.state.devices),
            "new_devices": kinds.count("new_device"),
            "full_scan": bool(self.state.devices) and bool(self.state.services),
            "cert_warnings": kinds.count("cert_expiring"),
            "recoveries": kinds.count("service_up"),
            "level": self.state.level,
            "form": self.state.form,
            "path": self.state.path_choice,
        }

    def _unlock_achievements(self) -> None:
        """Desbloquea logros nuevos y los anuncia."""
        unlocked = set(xp_mod.evaluate_achievements(self._stats()))
        new = unlocked - set(self.state.achievements)
        if not new:
            return
        catalog = {a["id"]: a for a in xp_mod.achievement_catalog()}
        for achievement_id in sorted(new):
            self.state.achievements.append(achievement_id)
            info = catalog.get(achievement_id, {})
            self.log_event(f"Logro desbloqueado: {info.get('title', achievement_id)}", "info")
            audit.record({"kind": "achievement", "id": achievement_id}, demo=self.demo)

    def _context_snapshot(self) -> str:
        """Snapshot compacto de la red para el cerebro."""
        return snapshot_context(self.state)

    # -- UI --------------------------------------------------------------
    def _refresh_ui(self) -> None:
        try:
            self.query_one(PetPanel).refresh_state(self.state)
            self.query_one(StatusPanel).refresh_state(
                self.state,
                ai_status=self.brain.status,
                local=self._local,
                sweep=self._sweep,
            )
            bar = self.query_one("#status-bar", Static)
            missing, total = xp_mod.xp_to_next_level(self.state.xp)
            spend = self.brain.budget
            cambios = len(self._last_events)
            nuevos = sum(1 for e in self._last_events if e.get("kind") == "new_device")
            barra_cambios = f" · cambios {cambios}"
            if nuevos:
                barra_cambios += f" (+{nuevos} nuevos)"
            bar.update(
                f"{self.state.name} · nivel {self.state.level} · {self.state.xp} XP "
                f"(faltan {missing}/{total}) · {self.state.mood}{barra_cambios} · "
                f"{self.brain.status} · "
                f"tokens {spend.prompt_tokens}p {spend.completion_tokens}c "
                f"{spend.reasoning_tokens}r"
            )
        except Exception:  # noqa: BLE001 - antes del mount
            pass

    def log_event(self, message: str, severity: str = "info") -> None:
        with contextlib.suppress(Exception):
            self.query_one(LogPanel).log(message, severity)

    # -- acciones ---------------------------------------------------------
    def action_scan(self) -> None:
        self.run_worker(self._cycle(), exclusive=False)

    def action_cycle(self) -> None:
        self.run_worker(self._cycle(), exclusive=False)

    def action_pause(self) -> None:
        self.paused = not self.paused
        self.log_event("Ciclo pausado." if self.paused else "Ciclo reanudado.")

    def action_refresh(self) -> None:
        self._refresh_ui()

    def action_help(self) -> None:
        self.push_screen(HelpScreen())

    def action_history(self) -> None:
        self.push_screen(HistoryScreen(cycles=self.state.cycles))

    def action_focus_chat(self) -> None:
        self.query_one("#chat-input").focus()

    def action_focus_chat_log(self) -> None:
        """Enfoca el historial del chat para poder recorrerlo con PgUp/PgDn."""
        try:
            self.query_one("#chat-log").focus()
        except Exception:  # noqa: BLE001 - el historial es opcional
            self.log_event("No hay historial de chat para recorrer.")

    def action_toggle_chat(self) -> None:
        """Alterna el chat entre tamaño normal y expandido."""
        panel = self.query_one(ChatPanel)
        expanded = panel.has_class("expanded")
        if expanded:
            panel.remove_class("expanded")
            self.log_event("Chat en tamaño normal.")
        else:
            panel.add_class("expanded")
            self.log_event("Chat expandido: más espacio para leer (w para volver).")

    async def on_input_submitted(self, event) -> None:
        question = event.value.strip()
        if not question:
            return
        event.input.value = ""
        chat = self.query_one(ChatPanel)
        chat.show_user(question)
        if not self.brain.available:
            chat.show_system("El cerebro IA no está disponible (sin API key).")
            return
        context = self._context_snapshot()
        answer = ""
        streamed = False
        try:
            async for piece in self.brain.stream_chat(question, context=context):
                if not streamed:
                    chat.start_stream()
                    streamed = True
                chat.write_chunk(piece)
                answer += piece
        except Exception as exc:  # noqa: BLE001 - el chat nunca debe romper la app
            self.log_event(f"El chat falló: {type(exc).__name__}", "medium")
        if streamed:
            chat.end_stream()
            self.state.xp += xp_mod.XP_REWARDS["chat"]
            self.state.record_path_action("chat")
        elif not answer:
            answer = await self.brain.chat(question, context=context)
            if answer:
                chat.show_bot(answer)
                self.state.xp += xp_mod.XP_REWARDS["chat"]
                self.state.record_path_action("chat")
        if not answer:
            chat.show_system("No pude responder ahora; el proxy puede estar caído.")
