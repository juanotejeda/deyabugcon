# PetSec — comandos de uso diario
# (uv corre en el PATH por defecto tras instalar uv; si no: export PATH="$HOME/.local/bin:$PATH")

PY ?= uv run

.PHONY: help install dev test lint fmt run demo scan status talk report history rehearse clean

help:  ## Muestra esta ayuda
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

install:  ## Instala las dependencias (uv sync)
	uv sync

dev:  ## Instala las dependencias en modo editable
	uv sync --all-groups

test:  ## Corre los tests
	uv run pytest -q

lint:  ## Chequea estilo y errores
	uv run ruff check
	uv run ruff format --check

fmt:  ## Formatea el código
	uv run ruff format
	uv run ruff check --fix

run:  ## Abre la TUI sobre la red real
	uv run petsec

demo:  ## Abre la TUI con la red ficticia (no toca la LAN)
	uv run petsec demo

scan:  ## Escaneo puntual de la red
	uv run petsec scan

status:  ## Estado de la mascota
	uv run petsec status

talk:  ## Le pregunta al cerebro (make talk "qué cambió")
	uv run petsec talk "$(or $(Q),qué cambió en mi red?)"

report:  ## Reporte ejecutivo generado por la IA
	uv run petsec report

history:  ## Últimos eventos registrados
	uv run petsec history

rehearse:  ## Ensaya la demo de 5 minutos (verifica cada paso)
	uv run python scripts/demo_rehearsal.py

rehearse-demo:  ## Ensaya la demo de 5 minutos con la red ficticia
	uv run python scripts/demo_rehearsal.py --demo

clean:  ## Borra caches y el estado local (demo y real)
	rm -rf .pytest_cache .ruff_cache
	rm -f ~/.local/state/petsec/state.json ~/.local/state/petsec/state-demo.json
	rm -f ~/.local/state/petsec/audit.jsonl ~/.local/state/petsec/audit-demo.jsonl
