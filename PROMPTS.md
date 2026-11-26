# PROMPTS — Secuencia de fases para la IA del reto

> Cada fase es un prompt **copiable y pegable** en la IA del reto. El contexto
> común es `PETSEC.md` (la IA debe leerlo antes de cada fase).
>
> **Estado actual**: las fases 1 a 8 ya están implementadas y commiteadas (ver
> `PETSEC.md` §8). La IA del reto **no debe reescribirlas**: partir de la fase 9
> (robustez, streaming del chat, reporte diario en la TUI, tendencia) y luego la 10.
>
> **Regla de oro**: al terminar cada fase, `uv run pytest` debe estar verde y
> `uv run ruff check` limpio, y hay que commitear. Si no compila, no se avanza.
> Si una fase se demora, se recorta alcance de esa fase, nunca de las siguientes.

Comando de la IA del reto, por fase: leer `PETSEC.md` + la fase actual + escribir código.

---

## Fase 1 — Esqueleto TUI (h0–h2)
**Prompt**: "Leé `PETSEC.md` y `ENGAGEMENT.md`. Implementá la Fase 1: proyecto Python
con Textual 8.2.8, `pyproject.toml` ya configurado (uv, pytest asyncio_mode=auto,
ruff). Entry point `petsec` (`src/petsec/__init__.py` → `cli.py`). App Textual con
layout de 3 paneles: mascota (izq), log de eventos (centro), estado de red (der),
con `Header`/`Footer`. Una mascota ASCII animada placeholder (frames con
`set_interval`). `cli.py` con subcomandos `version` y default que abre la TUI.
Tests con `Pilot` que verifican que la app monta y muestra los 3 paneles."

**Listo cuando**: `petsec` abre la TUI con 3 paneles y la mascota anima; `uv run pytest` verde; hay un test con `Pilot`.

## Fase 2 — Mascota viva (h2–h5)
**Prompt**: "Fase 2. Implementá `store/jsonstore.py` (atómico con `os.replace`,
versionado, tolera corrupto) y `pet/state.py` (PetState con mood/hunger/energy/xp/
level/form, reloj inyectable, decaimiento por tick de reloj). `pet/moods.py` función
pura `derive_mood`. `pet/xp.py` niveles/formas. Sprite en `ui/widgets/pet.py` que
reacciona al estado (frames distintos por mood/forma). Tests del store (incluye
simulación de fallo al escribir), del decaimiento con reloj falso, de moods y de xp."

**Listo cuando**: el estado sobrevive reinicio, los tests cubren decaimiento con reloj inyectado y la moods es pura y testeada.

## Fase 3 — Módulos de red (h5–h10)
**Prompt**: "Fase 3. `net/discover.py` (ruta por defecto + CIDR, ping sweep concurrente
con `asyncio`, parseo de `ip neigh`, sin scapy ni root), `net/ports.py` (TCP connect
con `asyncio` + semáforo), `net/services.py` (banner grabbing + fingerprint),
`net/tls.py` (cert con issuer/expiración/days_left), `net/dns.py` (dnspython async).
Tests **sin red real**: parsers puros con fixtures, y los scans contra un servidor
local de test en localhost (127.0.0.1) o con fakes. Cada módulo con docstring de
contrato."

**Listo cuando**: `pytest` verde sin tocar la LAN; `parse_ip_neigh` tiene casos de fixture; el escaneo de puertos está acotado por semáforo.

## Fase 4 — Cerebro IA (h10–h13)
**Prompt**: "Fase 4. `pet/brain.py`: cliente OpenAI-compatible con base_url/model/api_key
por env (`PETSEC_AI_BASE_URL`, `PETSEC_AI_MODEL`, `PETSEC_AI_API_KEY`) y fallback a
`~/.local/share/opencode/auth.json` (provider `retoia`); si no hay key, modo silencioso
sin romper la app. `max_tokens >= 800`; validar `content` no vacío y
`finish_reason != 'length'`; reintento con más tokens (máx 2). Presupuesto
cumulative de prompt/completion/reasoning tokens persistido. Snapshot de red como
prefijo estable del prompt (aprovechar caché del proxy). Contexto de chat ≤2 KB.
Chat en la TUI (`ui/widgets/chat.py`) con streaming. Tests con un cliente falso
(respuesta vacía, finish_reason=length, timeout)."

**Listo cuando**: los tests cubren respuesta vacía/timeout y el presupuesto acumula tokens; el chat renderiza en la TUI.

## Fase 5 — Ciclo autónomo y auditoría (h13–h17)
**Prompt**: "Fase 5. `net/watch.py`: ciclo autónomo (intervalo configurable, default 60s)
que descubre, escanea, chequea TLS/DNS, compara contra snapshot previo y emite
eventos `service_down`, `service_up`, `new_device`, `cert_expiring`, `dns_changed`.
La IA se invoca **solo si hubo cambios**. `store/audit.py` (JSONL append-only,
`record`/`recent`/`query`) y pantalla de historial consultable en la TUI. Lease para
no solapar ciclos. La IA explica cada alerta nueva y guarda la explicación."

**Listo cuando**: un ciclo con cambios llama a la IA una vez; un ciclo sin cambios no llama; los eventos quedan en el log y en la pantalla de historial.

## Fase 6 — XP, evolución y logros (h17–h20)
**Prompt**: "Fase 6. `pet/xp.py` completo: XP por acción (ciclo completado, alerta
detectada, equipo nuevo, escaneo completo), niveles, formas (egg→hatch→adult→
guardian) con umbral documentado, y logros desbloqueables con su condición. La TUI
muestra barra de XP y POP de nivel con animación. Tests de umbrales y de logros."

**Listo cuando**: los umbrales de nivel/forma tienen test; subir de nivel actualiza la UI y deja rastro en la auditoría.

## Fase 7 — Pulido de TUI (h20–h26)
**Prompt**: "Fase 7. `ui/theme.py` con paleta propia y CSS de Textual; pantallas
home/devices/chat/history/help; atajos (q, c, s, r, d, l, ?, p); animaciones de
transición; barra de estado con nivel, tokens gastados y estado del proxy; mensajes
de error amigables (sin traceback). Tests con `Pilot` de navegación y atajos."

**Listo cuando**: se navega entre pantallas con atajos, los errores se muestran inline y no tiran la app.

## Fase 8 — Modo demo (h26–h30)
**Prompt**: "Fase 8. Modo demo: `petsec demo` (o `PETSEC_DEMO=1`) con una semilla de
red ficticia determinista (dispositivos, puertos, alertas) y un replay cronometrado
de eventos (caída → recuperación) que no depende de la LAN. Debe permitir ensayar la
demo completa offline."

**Listo cuando**: `petsec demo` muestra un ciclo completo con alertas sin tocar la red real.

## Fase 9 — Robustez y documentación (h30–h34)
**Prompt**: "Fase 9. El proyecto ya tiene las fases 1 a 8 implementadas y los tests
verdes: NO reescribas lo que funciona. Trabajá sobre lo que falta: (a) streaming en
el chat de la TUI con el SDK OpenAI, (b) reporte diario en la TUI, (c) historial con
tendencia simple (últimos N ciclos) sin depender de librerías nuevas, (d) tests
end-to-end del flujo principal, manejo de errores (proxy
caído, sin red, sin permisos, cert inválido), `README.md` con instalación, uso,
capturas y **checklist de la demo** (guion de 5 min paso a paso), y
`DEMO_CHECKLIST.md` si conviene. Sin secrets en el repo."

**Listo cuando**: `pytest` verde completo, README con guion de demo, y el repo no contiene ninguna key.

## Fase 10 — Congelamiento (h34–h37)
**Prompt**: "Fase 10. Solo bugs críticos: reproducibles y con impacto en la demo.
Nada de features nuevas. Dejá el repo limpio, `pytest` verde, `ruff` limpio, README
final y checklist de demo verificado. Resumí cambios y riesgos abiertos."

**Listo cuando**: la demo ensayada pasa de punta a punta y no hay TODOs abiertos en el camino crítico.
