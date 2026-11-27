# PETSEC — Especificación técnica

> Este documento es el **contrato técnico** de PetSec. La IA del reto escribe el
> código respecting este documento. Cada fase de `PROMPTS.md` referencia esta
> spec como contexto. Si el código y esta spec discrepan, la spec manda.
>
> Reglas de la IA: no inventes dependencias fuera de `pyproject.toml`, no
> inventes módulos fuera del árbol de la §2, no amplíes el alcance de la §4.

---

## 1. Propósito

PetSec es un tamagotchi de seguridad que vive en la terminal:

- **Adopta** la red local del usuario (descubre equipos, puertos, servicios, TLS, DNS).
- **Vigila** de forma continua (ciclo autónomo con chequeos programados).
- **Reacciona**: la mascota tiene ánimo, hambre, energía y XP derivados del estado real.
- **Explica**: un cerebro IA (proxy del reto) interpreta el estado, responde consultas
  en lenguaje natural y explica alertas.
- **Evoluciona**: 4 formas (huevo → cría → adulto → guardián) + logros.

Todo el escaneo es **local**. La IA es **opcional y degradable**: si el proxy falla,
PetSec sigue funcionando en "modo silencioso" (muestra un aviso y sigue).

## 2. Árbol de paquetes

```
src/petsec/
  __init__.py        # entrypoint -> petsec.cli.run()
  cli.py             # argparse: scan, status, talk, config, demo, version
  pet/
    state.py         # estado de la mascota (sigue, mood, energy, hunger, xp, level, form)
    moods.py         # estado de ánimo derivado del estado de red + de la mascota
    xp.py            # XP, niveles, formas, logros
    brain.py         # cliente IA (SDK OpenAI) + presupuesto + caché
  net/
    discover.py      # inventario LAN (ping sweep + `ip neigh`)
    ports.py         # escaneo TCP concurrente con límite
    services.py      # banner grabbing + fingerprint por puerto
    tls.py           # certificados: emisor, expiración, cadena
    dns.py           # resoluciones y vigilancia DNS
    diagnose.py      # diagnóstico de host: ping, traceroute, DNS inverso, puertos
    watch.py         # ciclo autónomo: chequeos programados y alertas
  ui/
    app.py           # App Textual: layout, pantallas, bindings
    theme.py         # paleta y variables de tema
    widgets/
      pet.py         # widget de la mascota (sprite ASCII animado)
      log_panel.py   # log de eventos
      status_panel.py# estado de red/alertas/XP
      chat.py        # chat con el cerebro IA
      alerts.py      # lista de alertas activas
  store/
    jsonstore.py     # persistencia JSON atómica versionada
    audit.py         # log de eventos consultable
tests/               # pytest (asyncio_mode = auto)
```

Reglas de importación: `ui/` importa de `pet/`, `net/`, `store/`. `pet/` y `net/`
**nunca** importan de `ui/`. `store/` no importa nada del proyecto salvo `pet/state.py`.

## 3. Contratos de módulos

### 3.1 `store/jsonstore.py`
- API: `load(path) -> dict | None`, `save(path, data)` **atómico** (escribir a
  `path.tmp` y `os.replace`), `migrate(data) -> dict`.
- Formato versionado: `{"version": 1, ...payload}`.
- Escrituras siempre atómicas; lectura tolera archivo corrupto (devuelve `None` y
  loguea, no revienta).
- Ubicación por defecto: `$XDG_STATE_HOME/petsec/state.json` (fallback `~/.local/state/petsec/state.json`).

### 3.2 `pet/state.py`
Dataclass `PetState` con: `name`, `mood` (`happy|ok|worried|sick|asleep`),
`hunger` (0-100), `energy` (0-100), `xp` (int), `level` (int), `form`
(`egg|hatch|adult|guardian`), `log` (eventos), `born_at`, `last_seen`.
- `PetState.load()/save()` vía `jsonstore`.
- El decaimiento de hambre/energía es **por reloj** (no depende de la red) y usa un
  reloj inyectable (`now_fn`) para tests deterministas.

### 3.3 `pet/xp.py`
- `level_for_xp(xp) -> int`, `xp_for_level(level) -> int`, `xp_to_next_level(xp) -> (int, int)`.
- `form_for_level(level, path) -> str`: la forma depende del nivel **y de la ruta elegida**.
- Curva: niveles 1..N con XP creciente.
- **Etapas evolutivas** (`STAGES`), en orden:
  | Etapa | Nivel | Forma | Título |
  |---|---|---|---|
  | `egg` | 1–2 | `egg` | Huevo |
  | `cracked_egg` | 3 | `cracked_egg` | Huevo agrietado |
  | `hatchling` | 4 | `hatchling` | Cría |
  | `juvenile` | 5–6 | `juvenile` | Joven |
  | `branch` | 7–8 | `sentinel` **o** `analyst` | Centinela / Analista |
  | `final` | 9+ | `guardian` | Guardián |
- **Ramas**: al llegar al nivel 7 la ruta se elige por cómo se usa la mascota y queda
  **congelada** (como en Digimon):
  - `sentinel` (Centinela): aprobar equipos → puntos `sentinel`.
  - `analyst` (Analista): chatear con el cerebro, pedir reportes, pedir explicaciones
    → puntos `analyst`.
  - Empate → `sentinel`. Las dos rutas convergen en `guardian` (nivel 9).
- La rama se registra con `PetState.record_path_action("approve"|"chat"|"report"|"explanation")`
  y se calcula con `path_from_points()`.
- Logros: dataclass `Achievement(id, title, description, condition)` + evaluación
  determinista sobre el estado y los eventos. Al menos: primera alerta, red completa
  escaneada, primer equipo nuevo detectado, certificado por vencer detectado,
  recuperación de servicio, eclosión, nivel 3, nivel 5, nivel 7, nivel 9.

### 3.4 `pet/moods.py`
- `derive_mood(pet: PetState, net_summary: NetSummary) -> str`.
- Reglas: servicio caído o alerta crítica → `sick`; alertas medias → `worried`;
  cert por vencer <14d → `worried`; todo sano → `happy`; energía < 20 → `asleep`/`ok`.
- Función pura, sin I/O, testeable.

### 3.5 `net/discover.py`
- Descubre la LAN local desde la interfaz por defecto (leer `/proc/net/route` o
  `ip route` para la ruta por defecto; CIDR de `ip -4 addr`).
- **Sin scapy, sin root**: ping sweep concurrente (`asyncio.create_subprocess_exec`)
  + parseo de `ip neigh` (`ip -br neigh` o `ip neigh`) para MAC/hostname.
- Si `ip neigh` no está disponible, funciona igual solo con IPs.
- API: `async def discover(subnet: str | None = None, timeout: float = 1.0) -> list[Device]`
  y `parse_ip_neigh(output: str) -> list[NeighEntry]`.
- `Device`: `ip`, `mac`, `hostname`, `vendor_guess`, `first_seen`, `last_seen`,
  `is_new`.

### 3.6 `net/ports.py`
- `async def scan_ports(host: str, ports: list[int], concurrency: int = 64,
  timeout: float = 1.5) -> dict[int, str]` (puerto → estado `"open"/"closed"/"filtered"`).
- Concurrencia acotada por `asyncio.Semaphore`. Top puertos por defecto (22, 53, 80,
  443, 445, 3306, 5432, 6379, 8000, 8080, 8443, 9100) + rango configurable.

### 3.7 `net/services.py`
- `async def fingerprint(host, port, banner) -> str` (nombre tentativo del servicio:
  `ssh`, `http`, `https`, `smtp`, `mysql`, `redis`, `rdp`, `unknown`).
- `async def grab_banner(host, port, timeout) -> str | None`.

### 3.8 `net/tls.py`
- `async def inspect_cert(host, port=443, timeout) -> CertInfo | None` con
  `subject`, `issuer`, `not_before`, `not_after`, `days_left`, `self_signed`.
- Alerta si `days_left < 14`.

### 3.9 `net/diagnose.py`
Diagnóstico de un host concreto (todo local, sin root):
- `ping_stats(host, count=3) -> PingStats`: paquetes enviados/recibidos, min/avg/max y
  pérdida. Parser puro `parse_ping_output`.
- `traceroute(host, max_hops=8) -> list[Hop]`: camino con `traceroute -n`. Se prueba
  primero en modo ICMP (`-I`), que es el que responde en routers domésticos; si no
  devuelve IPs se reintenta en UDP. Parser puro `parse_traceroute`.
- `reverse_dns(ip) -> str | None`: PTR con `dig +short -x`.
- `inspect(host, ports) -> HostReport` y `report_lines(report)`: todo junto.
- CLI: `petsec inspect <host> [--ports 22,80,443] [--hops N] [--no-ai]`, que suma el
  análisis del cerebro (`Brain.diagnose_host`).

### 3.10 `net/dns.py`
- `async def resolve(name) -> list[str]` con `dns.asyncresolver`.
- `async def watch_resolution(name, previous, timeout)` → evento `dns_changed`.

### 3.11 `net/watch.py`
- Ciclo autónomo: `async def run_cycle(state, brain, interval=60)` en loop.
- Cada ciclo: descubre, escanea puertos, chequea TLS/DNS, **compara contra el snapshot
  previo** y emite eventos: `service_down`, `service_up`, `new_device`, `cert_expiring`,
  `dns_changed`.
- **Solo llama a la IA si hubo cambios** (o si el chat lo pide). Nunca en el hot path
  de red: una caída del proxy no puede detener el monitoreo.

### 3.12 `pet/brain.py` — el cerebro
Cliente OpenAI-compatible:
- `base_url` = `PETSEC_AI_BASE_URL` (default `https://llm.retoia.app/v1`),
  `model` = `PETSEC_AI_MODEL` (default `retoia-auto`),
  `api_key` = `PETSEC_AI_API_KEY`; si falta, fallback a
  `~/.local/share/opencode/auth.json` → clave del provider `retoia`; si tampoco,
  **modo silencioso** (sin IA, con aviso visible en la TUI).
- `max_tokens` mínimo **800** (el modelo gasta tokens de razonamiento y con valores
  bajos devuelve contenido vacío con `finish_reason="length"`).
- Validar respuesta: `content` no vacío y `finish_reason != "length"`; si falla,
  reintento con más tokens (hasta 2 veces) y luego degradar sin romper la app.
- **Presupuesto**: contador cumulative de `prompt_tokens`, `completion_tokens`,
  `reasoning_tokens` (de `usage.completion_tokens_details`), persistido y visible en la TUI.
- **Caché de prompt**: el snapshot de red va como **prefijo estable** del prompt
  (el proxy cachea prefijos → el contexto grande es barato).
- Contexto acotado: nunca enviar el escaneo completo; enviar diffs y resúmenes
  (≤ ~2 KB para el chat).
- API de alto nivel:
  - `async def analyze_cycle(diff: str, events: list[str]) -> str` — resumen de 3 líneas.
  - `async def explain_alert(event: dict) -> str` — diagnóstico + acción sugerida.
  - `async def chat(question: str, context: str) -> str` — respuesta conversacional.
  - `async def daily_report() -> str` — reporte ejecutivo.

### 3.13 `pet/posture.py`
- `assess(services, devices, alerts) -> Posture` con `score` (0-100), `grade` y `findings`.
- Función pura y determinista (sin I/O) para poder testearla y mandarla al cerebro.
- Penalizaciones: servicio con riesgo conocido (8, tope 24), equipo sin aprobar
  (12, tope 30), certificado por vencer (6, tope 18), certificado vencido (12),
  servicio caído (6, tope 20). El score nunca baja de 0.
- `posture_lines(posture)` devuelve las líneas para la TUI y la CLI.
- La postura se incluye en el **snapshot** que ve la IA, así el reporte diario
  puede abrir con el número.

### 3.14 `store/audit.py`
- Log de eventos append-only: JSONL en `$XDG_STATE_HOME/petsec/audit.jsonl`.
- `record(event)`, `recent(n)`, `query(kind=None, since=None)`.

### 3.15 `ui/app.py`
- Layout de 3 paneles: **mascota** (izq), **log/alertas** (centro), **estado + red** (der).
- Barra de estado con: nivel/XP, tokens gastados, estado del proxy IA.
- Pantallas: `home` (dashboard), `devices`, `chat`, `history` (log), `help`.
- Bindings: `q` salir, `c` chat, `s` escaneo manual, `r` ciclo inmediato, `d` dashboard,
  `l` log, `?` ayuda, `p` pausar/reanudar ciclo.
- Todo trabajo de red corre con `@work` (Textual workers) para no bloquear la UI.
- Errores de red/proxy → mensajes amigables en un panel, nunca traceback en pantalla.

### 3.16 `cli.py`
Comandos: `scan` (un escaneo puntual, salida legible), `status` (estado+mascota),
`talk "<pregunta>"` (una pregunta al cerebro, imprime respuesta),
`config` (ver/editar config), `demo` (modo demo con semilla ficticia),
`version`. Default sin subcomando = abrir la TUI.

### 3.17 `ui/theme.py` + sprites
- Tema "de lujo": paleta propia (fondo oscuro, acentos), variables CSS de Textual.
- Sprites **ASCII puro** (no depender de Nerd Font del venue). 4 formas × estados de
  ánimo; animación por frames con `set_interval`.

## 4. Datos y estado

`state.json` (versionado) contiene:
```json
{
  "version": 1,
  "pet": {"name": "PetSec", "mood": "happy", "hunger": 80, "energy": 90,
          "xp": 120, "level": 2, "form": "egg", "born_at": "...",
          "path_points": {"sentinel": 1, "analyst": 0},
          "path_choice": null},
  "devices": [{"ip": "192.168.1.1", "mac": "...", "hostname": "...",
               "first_seen": "...", "last_seen": "...", "approved": true}],
  "services": [{"host": "192.168.1.10", "port": 22, "service": "ssh", "state": "open"}],
  "alerts": [{"id": "...", "kind": "service_down", "host": "...", "port": 443,
              "created_at": "...", "active": true, "explanation": "..."}],
  "achievements": ["first_alert", "level_3"],
  "spend": {"prompt_tokens": 0, "completion_tokens": 0, "reasoning_tokens": 0},
  "config": {"interval": 60, "ports": [22, 443], "ai_enabled": true}
}
```

## 5. Configuración

Variables de entorno (con defaults sensatos, cero configuración obligatoria):
`PETSEC_AI_BASE_URL`, `PETSEC_AI_MODEL`, `PETSEC_AI_API_KEY`, `PETSEC_STATE_DIR`,
`PETSEC_INTERVAL`, `PETSEC_PORTS`, `PETSEC_DEMO=1`.

## 6. Criterios globales de calidad

- `uv run pytest` verde y `uv run ruff check` limpio en **cada** fase.
- Todo módulo de red debe tener sus tests **sin acceso a internet ni a la LAN real**:
  parsers puros, fixtures y fakes (nunca escanear la red en un test).
- Sin `time.sleep` en tests; el tiempo es inyectable.
- Nada de `print()` en `ui/` o `pet/`: se usa el sistema de logs/widgets.
- Comentarios solo donde expliquen *por qué*, nunca *qué*.

## 7. Fuera de alcance (declarar en la demo)

Gestión/auditoría Wi-Fi, captura inalámbrica, ataque activo, exploited remoto.
PetSec solo **observa y explica**.

---

## 8. Estado de implementación (2026-11-27)

| Fase | Estado | Notas |
|---|---|---|
| 1 — Esqueleto TUI | ✅ | Layout de 3 paneles verificado con `scripts/tui_text.py` |
| 2 — Mascota viva | ✅ | `store/jsonstore`, `pet/state`, `pet/moods`, `pet/xp`, sprite animado |
| 3 — Módulos de red | ✅ | `ip neigh` + ping sweep, puertos, banners, TLS, DNS; tests sin LAN |
| 4 — Cerebro IA | ✅ | Cliente con reintentos, presupuesto prompt/completion/reasoning, snapshot cacheable |
| 5 — Ciclo autónomo | ✅ | Diff contra snapshot, alertas, ciclo de vida, auditoría JSONL, historial en TUI |
| 6 — XP/evolución/logros | ✅ | 4 formas, 8 logros, barra de XP, level up anunciado |
| 7 — Pulido de TUI | ✅ | Tema propio, onboarding, confirmaciones, atajos, errores amigables |
| 8 — Modo demo | ✅ | `petsec demo` con semilla ficticia y guion cronometrado; estado separado del real |
| 9 — Robustez/documentación | ✅ | Streaming en el chat, reporte diario en la TUI, tendencia por ciclo |
| 9.5 — Evolución por etapas | ✅ | Huevo → agrietado → cría → joven → Centinela/Analista → Guardián, con ramas por uso y animación |
| 10 — Congelamiento | ✅ | Bug de alertas-info corregido; suite verde, `ruff` limpio, demo ensayada (real y demo), release `v0.2.0` |

### Riesgos abiertos y limitaciones (declaradas para la demo)

- **Solo IPv4 de la LAN local**: no se rastrea internet ni se escanean rangos externos.
- **Cobertura depende del vecindario ARP**: un equipo que no responde a ICMP y no
  aparece en `ip neigh` no se ve. Por eso el escaneo combina ping + tabla ARP.
- **12 puertos por defecto**: se amplía con `PETSEC_PORTS="22,80,443,8000-8010"`.
- **No resuelve nombres**: los hostnames vienen del vecindario; no hay DNS inverso.
- **El nombre de la mascota y el escaneo quedan en el estado local**
  (`~/.local/state/petsec/`), fuera del repo.
- **La IA depende del proxy del reto**: sin key, PetSec sigue vigilando en modo
  silencioso (sin explicaciones ni chat).

### Decisiones tomadas durante la implementación

- **El modo demo tiene estado y auditoría propios** (`state-demo.json`, `audit-demo.jsonl`)
  para no contaminar el estado real de la red.
- **El primer escaneo es un inventario, no una alerta**: los equipos y servicios
  descubiertos en el primer ciclo se marcan `severity: info` y no bajan el ánimo.
- **Los equipos que no responden a ping pero aparecen en `ip neigh` con MAC** se cuentan
  como equipos; los estados `FAILED`/`INCOMPLETE` se descartan.
- **La IA es siempre opcional**: `Brain(enabled=False)` deja la app en modo silencioso.
- **Aprobación de equipos**: los equipos nuevos arrancan `approved=False` y la mascota
  queda `worried` hasta que el usuario los aprueba (tecla `a`); la aprobación se
  conserva entre ciclos.
- **El streaming del proxy mete el razonamiento en el contenido**: hay que filtrar los
  bloques `<think>...</think>` antes de mostrarlos.
- **El panel de log necesita altura explícita**: con `1fr` dentro de un contenedor
  `auto` quedaba en 0 filas; el layout está verificado con un test de regresión.
- **La rama evolutiva se decide por uso y se congela en el nivel 7**: aprobar
  equipos empuja a *Centinela* y chatear con el cerebro a *Analista*; a partir de
  ahí la ruta ya no cambia. Las dos ramas convergen en *Guardián* (nivel 9).
- **La evolución se anima en el widget, no con un `print`**: al cambiar de forma,
  `PetSprite` reproduce una secuencia de frames y vuelve al sprite normal.
- **El inventario inicial no genera alertas activas**: los eventos de severidad `info`
  quedan en el historial y en la auditoría, pero no cuentan como alarma (si no, una
  red sana mostraba "13 alertas activas" en el panel).
- **El análisis del ciclo es lo que hace útil al producto**: `Brain.analyze_cycle`
  resume en 3 líneas qué cambió; se muestra en el chat de la TUI, en `petsec scan` y en
  `petsec changes`. Los equipos nuevos se anuncian en el chat con su MAC y la acción a
  seguir (`a` para aprobar).
- **La máquina donde corre PetSec no es un vecino**: `discover()` la marca con
  `is_local` (y su hostname/MAC reales), no genera alerta de "equipo nuevo" y la TUI
  muestra la línea `red local: IP/CIDR · interfaz`. Si no hay ruta por defecto, el
  escaneo cae a la primera interfaz IPv4 privada que esté arriba.
- **El barrido ICMP es visible**: `SweepStats` cuenta IPs sondeadas y respondedoras;
  la CLI y la TUI lo muestran ("barrido ICMP: 9/254 IPs respondieron al ping").
- **La postura de seguridad se calcula sobre el estado real**: función pura en
  `pet/posture.py`, sin I/O, para poder testearla y mandarla al cerebro.
