# Notas de entorno (preparación previa al reto)

Todo verificado en esta máquina el 26/11/2026. Sirve de insumo para la IA del reto
y para el guion de la demo.

## Toolchain
- `uv 0.13.10` instalado en `~/.local/bin/uv` (instalado con el instalador de astral;
  la máquina **no tenía** `pip`, `ensurepip` ni `venv`).
- Proyecto en `/home/Juano/deyabugcon`, layout `src/`, Python `3.11` vía uv.
- Deps fijadas: `textual 8.2.8`, `openai 3.60.0`, `dnspython 2.9.2`, `rich 15.0.0`;
  dev: `pytest 9.2.0`, `pytest-asyncio 1.5.0` (`asyncio_mode = "auto"`), `ruff 0.17.6`.
- Comandos: `uv run pytest`, `uv run ruff check`, `uv run petsec`.

## Proxy de IA (verificado)
- Base URL: `https://llm.retoia.app/v1` · modelo: `retoia-auto` · API OpenAI-compatible.
- `GET /v1/models` → 200 con `retoia-auto` (con la key `sk-…` del provider `retoia`).
- La key **no** es un env var del sistema: vive en
  `~/.local/share/opencode/auth.json` → `{"retoia": {"key": "sk-…"}}`.
  De ahí sale el fallback de `pet/brain.py`.
- `POST /v1/chat/completions` funciona **con streaming** (`"stream": true` → SSE con
  `delta.content` y `[DONE]`).
- **Cuidado 1 — razonamiento**: el modelo puede devolver `reasoning_content` y
  consumir tokens extra. Con `max_tokens=20` la respuesta vino **vacía** con
  `finish_reason="length"`. Regla: `max_tokens >= 800` y validar que `content` no esté
  vacío antes de mostrarlo.
- **Cuidado 2 — caché de prompt**: `usage.prompt_tokens_details.cached_tokens` fue
  128/215 y 186/208 en pruebas. El proxy cachea prefijos → mandar el snapshot de red
  como **prefijo estable** hace que el contexto grande sea barato.
- **Cuidado 3 — desglose de gasto**: `usage.completion_tokens_details.reasoning_tokens`
  viene separado; hay que mostrarlo aparte del `completion_tokens` en el panel de gasto.
- Smoke test reproducible: `uv run python scripts/smoke_ai.py "pregunta"`.

## Red local de esta máquina (referencia, NO la del venue)
- Interfaz: `wlan0` con `192.168.1.106/24`, gateway `192.168.1.1`.
- Ruta por defecto vía `ip -4 route show default`; CIDR vía `ip -br -4 addr show`.
- **No existe el binario `arp`**: el vecindario se lee con `ip neigh show`
  (formato `IP dev IF lladdr MAC STATE`, con IPv6 y entradas `router`/`STALE` que hay
  que filtrar). Ping al gateway responde; IPs sinMAC no responden a ping (el escaneo
  debe combinar ping + `ip neigh` y no depender solo de ICMP).
- De aquí la decisión: **sin scapy y sin root**.

## Hallazgos durante la implementación
- `ip neigh` guarda los **intentos fallidos** del propio sweep: hay que filtrar los
  estados `FAILED`/`INCOMPLETE` o la red aparecen 254 equipos falsos.
- Con el filtro, la LAN real de esta máquina da **11 equipos** y 8 servicios abiertos
  (22/53/80 en el gateway, 80 en dos equipos, 445 local, 8080).
- Escaneo completo sobre esa LAN: **~16 s** con 12 puertos y 64 conexiones simultáneas.
- El `max_tokens=900` con el proxy da respuestas limpias; con 20 devolvió vacío.
- El proxy **cachea prefijos**: mandar el snapshot como prefijo estable abarata el contexto.
- En modo demo hay que **saltar el chequeo de certificados**: los IPs ficticios no
  routables hacen que cada TLS tarde su timeout y bloquea el ciclo.
- `Textual`: `Static` ya define `_render()` — no lo sobreescribas (rompe el render);
  usá `update()`. Y `content-align` requiere dos valores (`center middle`).
- `App.log` es método de la app: sobreescribirlo rompe el arranque (usá `log_event`).

## Decisiones tomadas (con el dueño)
- Modalidad **individual**, temática **01 — Seguridad general**, nombre **PetSec**
  (provisional).
- Stack **Python + Textual** (decisión del dueño). deyagotchi (Go) queda como
  **referencia de patrones** a portar: `lan` (`SubnetHosts`, `ParseNeigh`), `netwatch`
  (escalada + cooldown + lease), `state` (escritura atómica con `os.Rename`),
  `spend` (presupuesto), `xp`, `priv` (confirmaciones).
- Key de IA: `PETSEC_AI_API_KEY` → fallback `auth.json` → modo silencioso.
- Panel de gasto con prompt/completion/**reasoning** tokens.
- Sprites **ASCII puro** (no depender de Nerd Font del venue).
- **Evolución por etapas con ramas** (fase 9.5): huevo → huevo agrietado → cría →
  joven → Centinela/Analista → Guardián. La ruta se decide por el uso (aprobar
  equipos → Centinela; chatear con el cerebro → Analista) y se congela en el
  nivel 7; empate → Centinela. Ambas ramas convergen en Guardián (nivel 9).
- La **animación de eclosión** se reproduce en el widget (`PetSprite`) con
  `set_interval`, no con `print`: los frames de crack/eclosión son listas de líneas.

## Pendientes de preparación
- [x] Repo GitHub publicado: **https://github.com/juanotejeda/deyabugcon** (público, rama
      `main`, 18 commits). Push: `git push origin main`.
- [ ] Probar el proxy desde la compu del venue (misma key, misma red).
- [ ] Verificar que la terminal del venue renderiza bien los caracteres del tema.
- [ ] Ensayar `petsec demo` (semilla ficticia) aunque la demo real sea sobre la red del venue.

## Publicación (2026-11-27)

- `gh` (GitHub CLI) **2.106.0** instalado en `~/.local/bin/gh` (binario oficial, sin sudo).
  La máquina no traía `gh` ni `git` configurado con credenciales.
- Autorizado con device flow → cuenta `juanotejeda`, scopes `repo`, `read:org`, `gist`.
- `gh auth setup-git` deja el credential helper de gh para que `git push` funcione
  sin pedir usuario y contraseña.
- Repo público: **https://github.com/juanotejeda/deyabugcon**, rama `main`.
