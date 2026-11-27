# PetSec

**Tamagotchi de seguridad de red con IA, en tu terminal.**

PetSec adopta tu red local, la vigila de forma continua, reacciona a lo que
encuentra (ánimo, XP, evolución) y te explica lo que pasa en lenguaje natural.

```
   /\\_/\      PetSec · nivel 3 · 340 XP · worried
  ( o.o )     equipos: 11 · alertas activas: 1
   > ^ <     tokens: 412 prompt · 190 completion · 60 reasoning
  /|_|\
```

## Qué hace

| Módulo | Qué resuelve |
|---|---|
| **Inventario LAN** | Descubre equipos (ping sweep + `ip neigh`), IP/MAC/hostname, y alerta de equipos nuevos. Sin root y sin scapy. |
| **Escaneo TCP** | Barrido concurrente con límite de conexiones, banner grabbing y fingerprint de servicio. |
| **Riesgos conocidos** | Marca puertos expuestos (Telnet, SMB, Redis, MySQL…) con su nota de riesgo. |
| **TLS** | Lee el certificado: emisor, expiración, self-signed y alerta a <14 días. |
| **DNS** | Resuelve y vigila cambios de resolución. |
| **Ciclo autónomo** | Compara contra el snapshot previo y dispara alertas de caída, recuperación y equipos nuevos. |
| **Cerebro IA** | Explica los eventos, responde en lenguaje natural **en streaming** y arma el reporte. Todo con el presupuesto de tokens (prompt/completion/reasoning) a la vista. |
| **Mascota** | Empieza como **huevo** y evoluciona por etapas: huevo → huevo agrietado → cría → joven → **Centinela o Analista** → Guardián. XP, niveles, 11 logros y animación de eclosión. |
| **Ramas** | La ruta se define por cómo usás la mascota: aprobar equipos → *Centinela*; chatear con el cerebro → *Analista*. Se congela en el nivel 7 y ambas convergen en *Guardián*. |
| **Aprobación** | Los equipos nuevos quedan *sin aprobar* y la mascota se pone `worried` hasta que los aprobás (`a`). |

## Cómo lo lanzo

**Opción A — sin instalar nada (la del reto):**

```bash
cd /home/Juano/deyabugcon
uv sync          # instala dependencias (solo la primera vez)
uv run petsec    # abre la TUI sobre la red real
```

**Opción B — comando global `petsec` en el PATH:**

```bash
cd /home/Juano/deyabugcon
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
2. `~/.local/share/opencode/auth.json` → `retoia.key` (ya está en esta máquina)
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

`q` salir · `s` escanear · `r` ciclo inmediato · `p` pausar/reanudar · `c` chat ·
`l` historial · `a` aprobar equipos nuevos · `x` descartar alertas · `e` reporte diario ·
`f` alimentar a la mascota · `d` refrescar.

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

- [ ] `uv sync` hecho y `uv run pytest` verde
- [ ] `uv run petsec scan` responde sobre la red del venue
- [ ] `uv run petsec talk "hola"` responde (proxy con key cargada)
- [ ] `uv run petsec demo` levanta la TUI sin tocar la LAN
- [ ] `make rehearse` termina con "ENSAYO OK"
- [ ] Terminal con el tema renderizando bien (sprites ASCII puro: no depende de Nerd Font)
- [ ] Plan B: si la red del venue falla, se presenta con `petsec demo`

## Publicar el repo (para la entrega del reto)

El repo ya está publicado en **https://github.com/juanotejeda/deyabugcon** (público, rama
`main`). Para volver a subir cambios:

```bash
git push origin main
```

Si algún día hay que publicarlo en otra cuenta u organización:

```bash
# 1. Creá el repo vacío en GitHub/GitLab (sin README, sin .gitignore) desde tu cuenta.
# 2. Conectalo y subí todo:
git remote add origin https://github.com/<tu-usuario>/deyabugcon.git
git push -u origin main
```

Rama principal: `main`. Si preferís `master`, renombrala con
`git branch -m main master` antes del push.

Antes de subir, chequeo rápido:

```bash
git grep -nI "sk-"        # solo debe aparecer "sk-…" (placeholder) y "sk-test"
uv run pytest -q          # 95 tests verdes
uv run ruff check         # limpio
```

## Repo del reto

**https://github.com/juanotejeda/deyabugcon** (rama `main`, 18 commits, sin secretos).

Clonarlo y probarlo:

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
