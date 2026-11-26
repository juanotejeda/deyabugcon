# PetSec

**Tamagotchi de seguridad de red con IA, en tu terminal.**

PetSec adopta tu red local, la vigila de forma continua, reacciona a lo que
encuentra (ánimo, XP, evolución) y te explica lo que pasa en lenguaje natural.

> Estado: en desarrollo — el código lo escribe la IA del reto (RetoIA BugCON 2026)
> siguiendo [`PETSEC.md`](PETSEC.md) y la secuencia de fases de [`PROMPTS.md`](PROMPTS.md).

## Qué va a hacer

- **Inventario LAN**: descubrimiento de equipos (ping sweep + `ip neigh`), IP/MAC/hostname,
  detección de equipos nuevos.
- **Escaneo TCP concurrente** con límite, banner grabbing y fingerprint de servicio.
- **TLS**: emisor, expiración y alerta a <14 días del vencimiento.
- **Ciclo autónomo**: chequeos programados con alertas de caída, recuperación y
  equipos nuevos.
- **Cerebro IA** (proxy del reto): análisis de ciclo, chat en lenguaje natural y
  explicación de alertas, con presupuesto de tokens visible.
- **Mascota**: 4 formas (huevo → cría → adulto → guardián), XP, niveles y logros.

## Instalación

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync
```

## Uso

```bash
uv run petsec          # TUI
uv run petsec scan     # escaneo puntual
uv run petsec status   # estado de la mascota
uv run petsec talk "¿qué cambió en la red?"
uv run petsec demo     # modo demo con red ficticia (no toca la LAN)
```

Configuración por variables de entorno: `PETSEC_AI_BASE_URL`, `PETSEC_AI_MODEL`,
`PETSEC_AI_API_KEY`, `PETSEC_INTERVAL`, `PETSEC_PORTS`, `PETSEC_DEMO`.

## Desarrollo

```bash
uv run pytest
uv run ruff check
```

Ver [`NOTAS_ENTORNO.md`](NOTAS_ENTORNO.md) para el detalle del entorno verificado
(proxy, red, decisiones) y [`ENGAGEMENT.md`](ENGAGEMENT.md) para el alcance.
