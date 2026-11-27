"""CLI de PetSec: `petsec [comando]`."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from petsec import __version__
from petsec.net import diagnose
from petsec.net import watch as watch_mod
from petsec.net.ports import parse_ports
from petsec.pet import xp as xp_mod
from petsec.pet.brain import Brain, Budget
from petsec.pet.context import snapshot_context
from petsec.pet.moods import NetSummary, derive_mood
from petsec.pet.posture import assess, posture_lines
from petsec.pet.state import PetState
from petsec.store import audit
from petsec.store.jsonstore import default_state_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="petsec",
        description="PetSec — tamagotchi de seguridad de red con IA, en tu terminal.",
    )
    parser.add_argument("--version", action="version", version=f"petsec {__version__}")
    parser.add_argument("--demo", action="store_true", help="usar la red ficticia del modo demo")
    parser.add_argument("--state", type=Path, default=None, help="ruta del archivo de estado")
    parser.add_argument(
        "--no-ai", action="store_true", help="no consultar al cerebro IA (ahorra tokens)"
    )
    sub = parser.add_subparsers(dest="command")

    scan_parser = sub.add_parser("scan", help="escaneo puntual de la red")
    scan_parser.add_argument(
        "--no-ai",
        action="store_true",
        default=argparse.SUPPRESS,
        help="no consultar al cerebro IA (ahorra tokens)",
    )
    sub.add_parser("status", help="estado de la mascota")
    talk = sub.add_parser("talk", help="preguntarle al cerebro IA")
    talk.add_argument("question", nargs="+", help="pregunta en lenguaje natural")
    sub.add_parser("config", help="mostrar la configuración actual")
    sub.add_parser("demo", help="modo demo con red ficticia")
    sub.add_parser("history", help="últimos eventos registrados")
    sub.add_parser("report", help="reporte ejecutivo generado por la IA")
    changes = sub.add_parser("changes", help="qué cambió en la red desde el último escaneo")
    changes.add_argument("--no-ai", action="store_true", help="no consultar al cerebro IA")
    inspect = sub.add_parser("inspect", help="diagnóstico de un host: ping, traceroute, puertos")
    inspect.add_argument("host", help="IP o nombre del host a diagnosticar")
    inspect.add_argument("--ports", default=None, help="puertos a probar (ej 22,80,443)")
    inspect.add_argument("--hops", type=int, default=8, help="saltos máximos del traceroute")
    inspect.add_argument("--no-ai", action="store_true", help="no consultar al cerebro IA")
    return parser


def _load_state(path: Path | None, demo: bool = False) -> PetState:
    return PetState.load(path or default_state_path(demo=demo))


def cmd_scan(args: argparse.Namespace) -> int:
    demo = args.demo or args.command == "demo"
    state = _load_state(args.state, demo=demo)

    async def run() -> None:
        first_run = not state.devices
        result = await watch_mod.run_cycle(
            known_devices=state.devices,
            known_services=state.services,
            ports=parse_ports(os.environ.get("PETSEC_PORTS")),
            demo=demo,
        )
        if not result.devices and not demo:
            print(
                "No encontré equipos en la red local. "
                "¿Estás conectado al mismo Wi-Fi? (probá `petsec demo` para ver la demo)."
            )
        local = result.local or {}
        if local.get("ip") and not demo:
            print(f"Esta máquina: {local.get('ip')} ({local.get('cidr')}) en {local.get('dev')}")
        if result.sweep.scanned:
            print(f"Barrido ICMP: {result.sweep.summary} en {result.sweep.scanned} IPs")
        vecinos = [d for d in result.devices if not d.is_local]
        print(f"Vecinos descubiertos: {len(vecinos)}")
        for device in result.devices:
            tag = " (esta máquina)" if device.is_local else ""
            print(f"  {device.ip:<16} {device.mac or '-':<18} {device.hostname or '-'}{tag}")
        print(f"\nServicios abiertos: {len(result.services)}")
        for service in result.services:
            risk = f"  ⚠ {service['risk']}" if service.get("risk") else ""
            print(f"  {service['host']}:{service['port']:<6} {service['service']}{risk}")
        if result.events:
            print("\nEventos:")
            for event in result.events:
                print(f"  [{event.get('severity', 'info')}] {event.get('kind')}: {event}")
        known_approved = {d.get("ip"): d.get("approved", True) for d in state.devices}
        state.devices = [
            {
                "ip": d.ip,
                "mac": d.mac,
                "hostname": d.hostname,
                "first_seen": d.first_seen,
                "last_seen": d.last_seen,
                "is_local": d.is_local,
                "approved": known_approved.get(d.ip, False),
            }
            for d in result.devices
        ]
        state.services = result.services
        for event in result.events:
            audit.record({"kind": event.get("kind"), **event})
        summary = NetSummary(
            devices=len(result.devices),
            open_services=len(result.services),
            critical_alerts=sum(1 for e in result.events if e.get("severity") == "critical"),
            warnings=sum(1 for e in result.events if e.get("severity") == "medium"),
            cert_expiring=sum(1 for e in result.events if e.get("kind") == "cert_expiring"),
            down_services=sum(1 for e in result.events if e.get("kind") == "service_down"),
            first_run=first_run,
        )
        state.mood = derive_mood(state, summary)
        gain = xp_mod.XP_REWARDS["scan"]
        for event in result.events:
            gain += xp_mod.XP_REWARDS.get(event.get("kind", ""), 0)
        state.xp += gain
        old_form = state.form
        new_form = state.sync_evolution()
        if new_form:
            print(xp_mod.evolution_message(old_form, new_form))
        state.save()

        # El análisis del cerebro: qué cambió y si hay que mirar algo.
        if result.events and not args.no_ai:
            brain = Brain(budget=Budget(state.spend))
            if brain.available:
                analysis = await brain.analyze_cycle(
                    _diff_text(result.events),
                    result.events,
                    context=snapshot_context(state),
                )
                if analysis:
                    print("\nCerebro:")
                    print(analysis)
                    state.spend = brain.budget.to_dict()
                    state.save()

    asyncio.run(run())
    return 0


def _event_line(event: dict) -> str:
    """Una línea legible para un evento."""
    kind = event.get("kind", "?")
    target = event.get("host") or event.get("ip") or event.get("name") or ""
    port = event.get("port")
    if port:
        target = f"{target}:{port}"
    extra = ""
    if kind == "new_device" and event.get("mac"):
        extra = f" ({event['mac']})"
    if kind == "cert_expiring":
        extra = f" (vence en {event.get('days_left')} días)"
    if kind == "dns_changed":
        extra = f" ({event.get('change', '')})"
    return f"{kind:<16} {target}{extra}".rstrip()


def _diff_text(events: list[dict]) -> str:
    """Resumen legible de los eventos del ciclo."""
    if not events:
        return "(sin cambios)"
    counts: dict[str, int] = {}
    for event in events:
        kind = str(event.get("kind", "?"))
        counts[kind] = counts.get(kind, 0) + 1
    return ", ".join(f"{kind}×{count}" for kind, count in sorted(counts.items()))


def cmd_changes(args: argparse.Namespace) -> int:
    """Qué cambió en la red desde el último escaneo, con análisis del cerebro."""
    demo = args.demo or args.command == "demo"
    state = _load_state(args.state, demo=demo)
    events = [e for e in audit.recent(40, demo=demo)][::-1]
    if not events:
        print("Todavía no hay eventos registrados. Corré `petsec scan` primero.")
        return 0
    kinds: dict[str, int] = {}
    for event in events:
        kind = str(event.get("kind", "?"))
        kinds[kind] = kinds.get(kind, 0) + 1
    print("Cambios registrados:")
    for kind, count in sorted(kinds.items(), key=lambda item: -item[1]):
        print(f"  {kind:<16} {count}")
    print("\nDetalle:")
    for event in events[-12:]:
        print(f"  [{event.get('severity', 'info'):<8}] {_event_line(event)}")
    if args.no_ai:
        return 0
    brain = Brain(budget=Budget(state.spend))
    if not brain.available:
        print("\n(cerebro IA no disponible: sin análisis)")
        return 0
    analysis = asyncio.run(
        brain.analyze_cycle(_diff_text(events), events, context=snapshot_context(state))
    )
    if analysis:
        print("\nCerebro:")
        print(analysis)
        state.spend = brain.budget.to_dict()
        state.save(args.state or default_state_path(demo=demo))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    state = _load_state(args.state, demo=args.demo or args.command == "demo")
    state.sync_evolution()
    print(
        f"{state.name} · nivel {state.level} · {state.xp} XP · "
        f"{xp_mod.form_title(state.form)} ({state.form})"
    )
    print(f"ánimo: {state.mood} · hambre {state.hunger:.0f} · energía {state.energy:.0f}")
    print(f"equipos: {len(state.devices)} · servicios: {len(state.services)}")
    missing, total, next_title = xp_mod.xp_to_next_form(state.xp, state.current_path())
    if next_title:
        print(f"próxima forma: {next_title} (faltan {missing}/{total} XP)")
    points = state.path_points
    print(
        f"rastro: Centinela {points.get('sentinel', 0)} · "
        f"Analista {points.get('analyst', 0)}"
        + (f" · ruta: {xp_mod.form_title(state.path_choice)}" if state.path_choice else "")
    )
    posture = assess(state.services, state.devices, state.alerts)
    for line in posture_lines(posture):
        print(line)
    spend = state.spend
    prompt = spend.get("prompt_tokens", 0)
    completion = spend.get("completion_tokens", 0)
    reasoning = spend.get("reasoning_tokens", 0)
    print(f"tokens: {prompt} prompt · {completion} completion · {reasoning} reasoning")
    return 0


def cmd_talk(args: argparse.Namespace) -> int:
    demo = args.demo or args.command == "demo"
    state = _load_state(args.state, demo=demo)
    brain = Brain(budget=Budget(state.spend))
    if not brain.available:
        print("El cerebro IA no está disponible (falta API key).", file=sys.stderr)
        return 1
    context = snapshot_context(state)
    answer = asyncio.run(brain.chat(" ".join(args.question), context=context))
    print(answer or "El cerebro no pudo responder ahora.")
    state.spend = brain.budget.to_dict()
    state.record_path_action("chat")
    state.save(args.state or default_state_path(demo=demo))
    return 0 if answer else 1


def cmd_config(args: argparse.Namespace) -> int:
    state = _load_state(args.state, demo=args.demo or args.command == "demo")
    config = {
        "interval": state.config.get("interval", 60),
        "ports": state.config.get("ports", parse_ports(None)),
        "state_file": str(args.state or default_state_path()),
        "ai_base_url": "https://llm.retoia.app/v1",
        "ai_model": "retoia-auto",
    }
    print(json.dumps(config, indent=2, ensure_ascii=False))
    return 0


def cmd_history(args: argparse.Namespace) -> int:
    demo = args.demo or args.command == "demo"
    for event in audit.recent(20, demo=demo):
        detail = json.dumps(event, ensure_ascii=False)
        print(f"{event.get('at', 0):.0f} [{event.get('kind')}] {detail}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    demo = args.demo or args.command == "demo"
    state = _load_state(args.state, demo=demo)
    brain = Brain(budget=Budget(state.spend))
    if not brain.available:
        print("El cerebro IA no está disponible (falta API key).", file=sys.stderr)
        return 1
    context = snapshot_context(state)
    report = asyncio.run(brain.daily_report(context=context))
    print(report or "No pude generar el reporte.")
    state.spend = brain.budget.to_dict()
    state.record_path_action("report")
    state.save(args.state or default_state_path(demo=demo))
    return 0 if report else 1


def cmd_inspect(args: argparse.Namespace) -> int:
    """Diagnóstico de un host: ping con latencia, traceroute, DNS inverso y puertos."""
    host = args.host
    ports = parse_ports(args.ports) if args.ports else []
    report = asyncio.run(
        diagnose.inspect(host, ports=ports, max_hops=max(0, min(int(args.hops), 20)))
    )
    summary = "\n".join(diagnose.report_lines(report))
    print(f"Diagnóstico de {host}")
    print(summary)

    if args.no_ai:
        return 0
    state = _load_state(args.state, demo=args.demo)
    brain = Brain(budget=Budget(state.spend))
    if not brain.available:
        print("\n(cerebro IA no disponible: sin análisis, el diagnóstico es el de arriba)")
        return 0
    answer = asyncio.run(brain.diagnose_host(host, summary, context=snapshot_context(state)))
    if answer:
        print(f"\nCerebro: {answer}")
        state.spend = brain.budget.to_dict()
        state.save(args.state or default_state_path(demo=args.demo))
    return 0


def cmd_tui(args: argparse.Namespace) -> int:
    from petsec.ui.app import PetSecApp

    demo = args.demo or args.command == "demo"
    state = _load_state(args.state, demo=demo)
    PetSecApp(state=state, demo=demo).run()
    return 0


def run(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    command = args.command or "tui"
    handlers = {
        "scan": cmd_scan,
        "status": cmd_status,
        "talk": cmd_talk,
        "config": cmd_config,
        "history": cmd_history,
        "inspect": cmd_inspect,
        "changes": cmd_changes,
        "report": cmd_report,
        "demo": cmd_tui,
        "tui": cmd_tui,
    }
    handler = handlers.get(command)
    if handler is None:
        parser.print_help()
        return 2
    try:
        return handler(args)
    except KeyboardInterrupt:
        print("\nCancelado.")
        return 130
    except Exception as exc:  # noqa: BLE001 - la CLI nunca muestra tracebacks
        print(f"Algo salió mal: {type(exc).__name__}: {exc}", file=sys.stderr)
        print("PetSec sigue guardando el estado; volvé a intentarlo.", file=sys.stderr)
        return 1
