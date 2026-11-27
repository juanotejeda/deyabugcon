"""Ensayo de la demo de 5 minutos: verifica cada paso y mide cuánto tarda.

Uso:
    uv run python scripts/demo_rehearsal.py           # sobre la red real
    uv run python scripts/demo_rehearsal.py --demo    # con la red ficticia
"""

from __future__ import annotations

import argparse
import asyncio
import time

from petsec.net import watch as watch_mod
from petsec.pet.brain import Brain, Budget
from petsec.pet.moods import NetSummary, derive_mood
from petsec.pet.state import PetState


def step(number: int, minutes: str, title: str) -> None:
    print(f"\n\033[1;36m[{number}] {minutes} — {title}\033[0m")


def ok(text: str) -> None:
    print(f"   \033[32m✓\033[0m {text}")


def warn(text: str) -> None:
    print(f"   \033[33m!\033[0m {text}")


def fail(text: str) -> None:
    print(f"   \033[31m✗\033[0m {text}")


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true", help="usar la red ficticia")
    args = parser.parse_args()

    state = PetState()
    brain = Brain(budget=Budget(state.spend))
    problems = 0

    step(1, "0:00–0:30", "La mascota nace y saluda")
    ok(f"nombre: {state.name} · forma: {state.form} · ánimo: {state.mood}")
    if brain.available:
        greeting = await brain.chat(
            "Presentate en una frase: ¿quién sos y qué vigilás?",
            context="equipos: 0\nservicios: ninguno\nalertas activas: ninguna",
        )
        if greeting:
            ok(f"saludo del cerebro: {greeting[:120]}")
        else:
            fail("el cerebro no respondió")
            problems += 1
    else:
        warn("cerebro sin key: la demo sigue, pero sin voz (modo silencioso)")

    step(2, "0:30–1:30", "Escaneo en vivo de la red")
    start = time.time()
    result = await watch_mod.run_cycle(demo=args.demo)
    elapsed = time.time() - start
    ok(f"{len(result.devices)} equipos · {len(result.services)} servicios · {elapsed:.1f}s")
    for service in result.services[:5]:
        risk = f"  ⚠ {service['risk']}" if service.get("risk") else ""
        ok(f"{service['host']}:{service['port']} {service['service']}{risk}")
    if not result.devices:
        fail("no se descubrió ningún equipo (¿misma red?)")
        problems += 1

    step(3, "1:30–2:30", "Se cae un servicio y la IA lo explica")
    fallen = result.services[0] if result.services else {"host": "demo", "port": 80}
    event = {
        "kind": "service_down",
        "host": fallen["host"],
        "port": fallen["port"],
        "service": fallen.get("service", "?"),
        "severity": "critical",
    }
    summary = NetSummary(
        devices=len(result.devices),
        open_services=len(result.services),
        critical_alerts=1,
        down_services=1,
    )
    state.mood = derive_mood(state, summary)
    ok(f"ánimo de la mascota: {state.mood}")
    if brain.available:
        explanation = await brain.explain_alert(event, context="equipos: 5\nservicios: ssh, http")
        if explanation:
            ok(f"IA: {explanation[:200]}")
        else:
            fail("la IA no explicó la alerta")
            problems += 1

    step(4, "2:30–3:30", "Chat: el usuario pregunta")
    if brain.available:
        hosts = ", ".join(d.ip for d in result.devices[:5])
        services = ", ".join(
            "{}:{}/{}".format(s["host"], s["port"], s["service"]) for s in result.services[:5]
        )
        answer = await brain.chat(
            "¿Qué es el puerto 22 y por qué aparece abierto?",
            context=f"equipos: {hosts}\nservicios: {services}",
        )
        if answer:
            ok(f"petsec > {answer[:200]}")
        else:
            fail("el chat no respondió")
            problems += 1

    step(5, "3:30–5:00", "Recuperación, XP, nivel up y evolución")
    from petsec.pet import xp as xp_mod

    state.xp += 260
    old_form = state.form
    new_form = state.sync_evolution()
    ok(f"nivel {state.level} · {state.xp} XP · forma {state.form}")
    if new_form:
        ok(xp_mod.evolution_message(old_form, new_form))
    else:
        warn("la mascota no evolucionó en este ensayo (ya estaba en esta forma)")
    ok(
        f"tokens gastados: {brain.budget.total} (prompt {brain.budget.prompt_tokens}, "
        f"completion {brain.budget.completion_tokens}, reasoning {brain.budget.reasoning_tokens})"
    )

    print("\n" + "-" * 60)
    if problems:
        print(f"ENSAYO CON {problems} PROBLEMA(S): revisá lo marcado con ✗ antes de la demo.")
        return 1
    print("ENSAYO OK: la demo de 5 minutos está lista.")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
