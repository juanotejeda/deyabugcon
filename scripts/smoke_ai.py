"""Smoke test del SDK OpenAI contra el proxy del reto.

Uso: uv run python scripts/smoke_ai.py "pregunta"
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from openai import OpenAI


def resolve_key() -> str | None:
    key = os.environ.get("PETSEC_AI_API_KEY")
    if key:
        return key
    auth = Path.home() / ".local/share/opencode/auth.json"
    if auth.exists():
        return json.loads(auth.read_text()).get("retoia", {}).get("key")
    return None


def main() -> int:
    key = resolve_key()
    if not key:
        print("sin key: modo silencioso")
        return 1
    client = OpenAI(
        api_key=key,
        base_url=os.environ.get("PETSEC_AI_BASE_URL", "https://llm.retoia.app/v1"),
        timeout=30.0,
    )
    q = sys.argv[1] if len(sys.argv) > 1 else "¿Qué es el puerto 22?"
    r = client.chat.completions.create(
        model=os.environ.get("PETSEC_AI_MODEL", "retoia-auto"),
        messages=[{"role": "user", "content": q}],
        max_tokens=900,
    )
    print("content:", (r.choices[0].message.content or "")[:200])
    print("finish:", r.choices[0].finish_reason)
    print("usage:", r.usage)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
