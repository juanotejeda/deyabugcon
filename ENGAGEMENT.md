# ENGAGEMENT — RetoIA BugCON 2026 (PetSec)

## Objetivo
Construir **PetSec**, un tamagotchi de seguridad de red con IA que vive en la
terminal: adopta la red local del usuario, la vigila de forma continua, reacciona
con ánimo/XP/evolución, y explica lo que encuentra con un modelo de lenguaje
(interpretación, chat en lenguaje natural, diagnóstico de alertas).

## Alcance
- **MVP (obligatorio)**: mascota viva con estado persistido; inventario LAN
  (ping sweep + `ip neigh`); escaneo TCP concurrente; banner grabbing y
  vencimiento de certificados TLS; ciclo autónomo con alertas de caída/recuperación/
  equipo nuevo; cerebro IA (chat + análisis de ciclo + explicación de alertas);
  auditoría de eventos; XP/niveles/evolución/4 formas.
- **Nivel 2 (si hay tiempo, en este orden)**: confirmaciones para acciones
  peligrosas; logros desbloqueables; reporte diario generado por IA; respuesta
  asistida con pasos de remediación; historial persistente con tendencia en la TUI.
- **Fuera de alcance (se declara en la demo)**: gestión/auditoría Wi-Fi, captura
  inalámbrica, ataque activo.

## Restricciones
- **El código lo escribe la IA del reto** (retoia-auto vía OpenCode). El equipo
  humano aporta investigación, entorno y prompts: está prohibido llegar con código
  escrito.
- **Python 3.11+** + **Textual** para la TUI; SDK OpenAI contra el proxy del reto
  (`https://llm.retoia.app/v1`, modelo `retoia-auto`).
- **Sin scapy y sin root**: descubrimiento con `ip neigh` + ping sweep.
- **La IA es opcional y degradable**: si el proxy cae, PetSec sigue vigilando.
- **Presupuesto de tokens acotado**: contexto ≤2 KB en chat, IA solo cuando hay
  cambios, snapshot como prefijo cacheable, gasto visible en la TUI.
- **Cero configuración obligatoria**: `petsec` arranca y funciona.
- Modalidad **individual**; temática **01 — Seguridad general**.

## Entregables
1. Repo con `src/petsec/` completo, `tests/` verdes, `ruff check` limpio.
2. `PETSEC.md` (spec), `PROMPTS.md` (secuencia de fases) y este `ENGAGEMENT.md`.
3. `README.md` con instalación, uso, capturas/GIF y **checklist de demo**.
4. TUI pulida con dashboard, chat, historial, y panel de gasto de tokens.
5. Modo demo (`petsec demo`) con semilla de red ficticia, por si la red del venue falla.
6. Demo de 5 min ensayada (guion en `README.md`).

## Preguntas abiertas
- **Temática**: confirmada 01 (Seguridad general). Confirmar al inscribirse por si
  BugCON cambió la numeración.
- **Nombre**: `PetSec` es provisorio; el nombre final se decide al inscribir
  (afecta README y título de la TUI, no la arquitectura).
- **Doble factor del wizard de inscripción**: la IA del reto debe arrancar en modo
  escritura sobre el repo, con `PETSEC.md` como contexto.
- **Red del venue**: si no hay red o no se puede hacer ping sweep, la demo usa el
  modo demo (semilla) — hay que ensayar ambas.
- **Tipografía**: los sprites son ASCII puro para no depender de Nerd Font del venue.
