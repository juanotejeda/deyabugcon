# PetSec

**Tamagotchi de seguridad de red con IA, en tu terminal.**

[![release](https://img.shields.io/github/v/release/juanotejeda/deyabugcon?label=release)](https://github.com/juanotejeda/deyabugcon/releases)
[![tests](https://img.shields.io/badge/tests-105%20verdes-22c55e)](https://github.com/juanotejeda/deyabugcon/actions)
[![python](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)

PetSec adopta tu red local, la vigila de forma continua, reacciona a lo que
encuentra (ánimo, XP, evolución) y te explica lo que pasa en lenguaje natural.

```
   /\\_/\      PetSec · nivel 3 · 340 XP · worried
  ( o.o )     equipos: 11 · alertas activas: 1
   > ^ <     tokens: 412 prompt · 190 completion · 60 reasoning
  /|_|\
```

## ▶ Iniciar PetSec (30 segundos)

```bash
git clone https://github.com/juanotejeda/deyabugcon.git
cd deyabugcon
uv sync
uv run petsec          # abre la TUI sobre tu red real
```

Sin `uv` instalado: `curl -LsSf https://astral.sh/uv/install.sh | sh`.

Atajos: `s` escanear · `c` chat con la IA · `a` aprobar equipos · `e` reporte ·
`f` alimentar · `p` pausar · `q` salir.

> **⬇ Descargar**: releases en
> [github.com/juanotejeda/deyabugcon/releases](https://github.com/juanotejeda/deyabugcon/releases)
> — código fuente y el **wheel** `petsec-0.1.0-py3-none-any.whl`.
> Instalación global desde el wheel: `uv tool install petsec-0.1.0-py3-none-any.whl`
> (o `pipx install ./petsec-0.1.0-py3-none-any.whl`).

> **PetSec es el desarrollo del equipo para el reto RetoIA BugCON 2026**
> (modalidad individual, temática 01 — Seguridad general). En este reto el código
> lo escribe la IA y el equipo humano aporta investigación, entorno y prompts: la
> especificación técnica vive en [`PETSEC.md`](PETSEC.md), la secuencia de fases en
> [`PROMPTS.md`](PROMPTS.md) y el alcance acordado en [`ENGAGEMENT.md`](ENGAGEMENT.md).
> Todo el escaneo es local y la IA es opcional: si el proxy del reto se cae,
> PetSec sigue vigilando la red.

## Qué hace

| Módulo | Qué resuelve |
|---|---|
| **Inventario LAN** | Descubre equipos (ping sweep + `ip neigh`), IP/MAC/hostname, y alerta de equipos nuevos. Sin root y sin scapy. El barrido es visible: "9/254 IPs respondieron al ping". |
| **Escaneo TCP** | Barrido concurrente con límite de conexiones, banner grabbing y fingerprint de servicio. |
| **Riesgos conocidos** | Marca puertos expuestos (Telnet, SMB, Redis, MySQL…) con su nota de riesgo. |
| **TLS** | Lee el certificado: emisor, expiración, self-signed y alerta a <14 días. |
| **DNS** | Resuelve y vigila cambios de resolución. |
| **Ciclo autónomo** | Compara contra el snapshot previo y dispara alertas de caída, recuperación y equipos nuevos. |
| **Análisis del ciclo** | Cada escaneo compara con el estado anterior, detecta equipos/servicios nuevos o caídos y **el cerebro resume en 3 líneas qué cambió y si hay que mirar algo**. Se ve en el chat de la TUI, en `petsec scan` y en `petsec changes`. |
| **Cerebro IA** | Explica los eventos, responde en lenguaje natural **en streaming** y arma el reporte. Todo con el presupuesto de tokens (prompt/completion/reasoning) a la vista. |
| **Mascota** | Empieza como **huevo** y evoluciona por etapas: huevo → huevo agrietado → cría → joven → **Centinela o Analista** → Guardián. XP, niveles, 11 logros y animación de eclosión. |
| **Ramas** | La ruta se define por cómo usás la mascota: aprobar equipos → *Centinela*; chatear con el cerebro → *Analista*. Se congela en el nivel 7 y ambas convergen en *Guardián*. |
| **Equipos nuevos** | Cada equipo que aparece en la red se detecta, se marca *sin aprobar*, la mascota se pone `worried` y el cerebro lo analiza. |
| **Diagnóstico de host** | `petsec inspect <ip>`: ping con latencia y pérdida, **traceroute** con los saltos, DNS inverso, puertos abiertos y el análisis del cerebro. |
| **Postura de seguridad** | Un puntaje 0–100 sobre lo que encontró: puertos con riesgo, equipos sin aprobar, certificados por vencer y servicios caídos. Sale en la TUI, en `petsec status` y abre el reporte de la IA. |
| **Aprobación** | Los equipos nuevos quedan *sin aprobar* y la mascota se pone `worried` hasta que los aprobás (`a`). |

## Cómo lo lanzo

**Opción A — sin instalar nada (la del reto):**

```bash
cd deyabugcon
uv sync          # instala dependencias (solo la primera vez)
uv run petsec    # abre la TUI sobre la red real
```

**Opción B — comando global `petsec` en el PATH:**

```bash
cd deyabugcon
uv tool install -e .   # deja el binario en ~/.local/bin/petsec
petsec                 # desde cualquier carpeta
petsec demo            # modo demo (red ficticia)
```

**Opción C — atajos con make:**

```bash
make install   # uv sync
make run       # TUI real
make demo      # TUI demo
make test      # 95 tests
make lint      # ruff check + format --check
make help      # todos los comandos
```

> Si `uv` no está en el PATH: `export PATH="$HOME/.local/bin:$PATH"`.

### Comandos

```bash
petsec            # TUI (dashboard + chat + historial)
petsec scan       # escaneo puntual, salida legible
petsec status     # estado de la mascota y gasto de tokens
petsec talk "¿qué cambió hoy en la red?"
petsec report     # reporte ejecutivo generado por la IA
petsec history    # últimos eventos registrados
petsec changes    # qué cambió desde el último escaneo + análisis del cerebro
petsec inspect 192.168.1.1 --ports 22,80,443   # ping + traceroute + puertos + IA
petsec config     # configuración y rutas efectivas
petsec demo       # modo demo: red ficticia, no toca la LAN
petsec --demo ... # mismo flag para cualquier comando
```

**Primer arranque**: al no existir estado, la TUI te muestra un onboarding de 30 s
(nombre de la mascota, cada cuánto vigilar, si activar el cerebro). Después queda
recordado en `~/.local/state/petsec/state.json`.

### Si la IA no responde
`petsec talk` y el chat necesitan la key del proxy. Se busca en este orden:
1. `PETSEC_AI_API_KEY` (variable de entorno)
2. `~/.local/share/opencode/auth.json` → `retoia.key` (si está instalado opencode)
3. sin key → **modo silencioso**: la red se sigue vigilando, solo no hay IA.

Sin IA el panel muestra `IA: sin conexión` y el resto del producto funciona igual.

### Configuración

| Variable | Default | Para qué |
|---|---|---|
| `PETSEC_AI_BASE_URL` | `https://llm.retoia.app/v1` | Proxy OpenAI-compatible |
| `PETSEC_AI_MODEL` | `retoia-auto` | Modelo |
| `PETSEC_AI_API_KEY` | — | Si falta, se busca en `~/.local/share/opencode/auth.json`; si tampoco, modo silencioso |
| `PETSEC_STATE_DIR` | `~/.local/state/petsec` | Estado y auditoría |
| `PETSEC_INTERVAL` | `60` | Segundos entre ciclos |
| `PETSEC_PORTS` | top 12 puertos | Ej: `22,80,8000-8010` |
| `PETSEC_DEMO` | `0` | `1` = modo demo |

## Atajos de la TUI

`q` salir · `s` escanear · `r` ciclo inmediato · `p` pausar/reanudar · `c` escribir al
cerebro · **`w` chat grande/pequeño** · `h` recorrer el historial del chat · `l` historial
de eventos · `a` aprobar equipos nuevos · `x` descartar alertas · `e` reporte diario ·
`f` alimentar a la mascota · `d` refrescar · `?` ayuda con todos los atajos.

El panel de chat es **grande y con scroll**: guardá el historial con `h` y recorrelo con
`PgUp`/`PgDn` (o la rueda del mouse). Con `w` el chat se expande al 70 % de la pantalla
para leer respuestas largas sin perder el dashboard.

## Demo de 5 minutos

| Min | Qué mostrar |
|---|---|
| 0:00–0:30 | La mascota nace y saluda: `petsec demo` (o la TUI) |
| 0:30–1:30 | Escaneo en vivo: `petsec scan` sobre la red del venue |
| 1:30–2:30 | Servicio caído → la mascota se pone `sick` y la IA explica el hallazgo |
| 2:30–3:30 | Chat: "¿qué es el puerto 22?" → respuesta con contexto real |
| 3:30–4:15 | El servicio vuelve: recuperación, XP y nivel up en pantalla; el huevo se agrieta |
| 4:15–5:00 | Logros, evolución y cierre: "un guardián que crece con tu red" |

### Ensayo automático de la demo

```bash
make rehearse        # ensaya los 5 pasos contra la red real (con IA incluida)
make rehearse-demo   # lo mismo con la red ficticia
```

Verifica cada paso del guion, mide cuánto tarda el escaneo y avisa si algún paso
falla. Correlo antes de subir al escenario.

### Checklist antes de presentar

Verificado el 2026-11-27 (`make rehearse` real y demo: **ENSAYO OK**).

- [ ] `uv sync` hecho y `uv run pytest` verde (105 tests)
- [ ] `uv run petsec scan` responde sobre la red del venue
- [ ] `uv run petsec talk "hola"` responde (proxy con key cargada)
- [ ] `uv run petsec demo` levanta la TUI sin tocar la LAN
- [ ] `make rehearse` termina con "ENSAYO OK"
- [ ] Terminal con el tema renderizando bien (sprites ASCII puro: no depende de Nerd Font)
- [ ] Plan B: si la red del venue falla, se presenta con `petsec demo`

## Repo del reto

**https://github.com/juanotejeda/deyabugcon** — rama `main`, sin secretos.

```bash
git clone https://github.com/juanotejeda/deyabugcon.git
cd deyabugcon
uv sync
uv run pytest -q      # 95 tests
uv run petsec demo    # demo con red ficticia, sin tocar la LAN
```

## Desarrollo

```bash
uv run pytest        # 95 tests, sin tocar la LAN ni el proxy
uv run ruff check
uv run ruff format
```

Documentos del proyecto: [`PETSEC.md`](PETSEC.md) (especificación técnica),
[`PROMPTS.md`](PROMPTS.md) (secuencia de fases), [`ENGAGEMENT.md`](ENGAGEMENT.md)
(alcance) y [`NOTAS_ENTORNO.md`](NOTAS_ENTORNO.md) (entorno verificado).
