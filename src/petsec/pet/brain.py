"""El cerebro de PetSec: cliente OpenAI-compatible contra el proxy del reto.

Reglas duras (ver `PETSEC.md` §3.11):
- `max_tokens >= 800`: el modelo gasta tokens de razonamiento y con valores bajos
  devuelve contenido vacío con `finish_reason="length"`.
- Se valida la respuesta; si viene vacía o truncada se reintenta con más tokens.
- El presupuesto (prompt/completion/reasoning) se acumula y se persiste.
- Si no hay proxy o key, PetSec sigue funcionando en **modo silencioso**.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

DEFAULT_BASE_URL = "https://llm.retoia.app/v1"
DEFAULT_MODEL = "retoia-auto"
MIN_TOKENS = 800
MAX_TOKENS = 4000

THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
OPEN_THINK_RE = re.compile(r"<think>.*", re.DOTALL | re.IGNORECASE)


def _is_transient(exc: Exception) -> bool:
    """¿El error es reintentable (red, timeout, 5xx)?"""
    name = type(exc).__name__
    if name in {"APIConnectionError", "APITimeoutError", "RateLimitError", "APIStatusError"}:
        return True
    status = getattr(exc, "status_code", None)
    return isinstance(status, int) and status >= 500


def strip_thinking(text: str) -> str:
    """Saca el razonamiento del modelo que algunos streams incluyen en el contenido."""
    cleaned = THINK_RE.sub("", text)
    cleaned = OPEN_THINK_RE.sub("", cleaned)
    return cleaned


SYSTEM_PROMPT = (
    "Sos el cerebro de PetSec, un tamagotchi que vigila la red local del usuario. "
    "Respondés en español rioplatense, conciso y técnico. "
    "Nunca inventás datos que no estén en el contexto: si falta información, decilo. "
    "Preferís 2 o 3 frases y viñetas cortas."
)


def resolve_api_key() -> str | None:
    """Key del proxy: env var primero, luego el auth.json de opencode."""
    key = os.environ.get("PETSEC_AI_API_KEY")
    if key:
        return key
    auth = Path.home() / ".local/share/opencode/auth.json"
    try:
        data = json.loads(auth.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    entry = data.get("retoia") or {}
    return entry.get("key") or None


class Budget:
    """Contador de tokens gastados."""

    def __init__(self, spend: dict[str, int] | None = None) -> None:
        self.prompt_tokens = int((spend or {}).get("prompt_tokens", 0))
        self.completion_tokens = int((spend or {}).get("completion_tokens", 0))
        self.reasoning_tokens = int((spend or {}).get("reasoning_tokens", 0))

    @property
    def total(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def add(self, usage: Any) -> None:
        if usage is None:
            return
        self.prompt_tokens += int(getattr(usage, "prompt_tokens", 0) or 0)
        self.completion_tokens += int(getattr(usage, "completion_tokens", 0) or 0)
        details = getattr(usage, "completion_tokens_details", None)
        if details is not None:
            self.reasoning_tokens += int(getattr(details, "reasoning_tokens", 0) or 0)

    def to_dict(self) -> dict[str, int]:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "reasoning_tokens": self.reasoning_tokens,
        }


class Brain:
    """Cliente de IA con presupuesto, caché de contexto y degradación suave."""

    def __init__(
        self,
        client: Any = None,
        model: str | None = None,
        base_url: str | None = None,
        api_key: str | None = None,
        budget: Budget | None = None,
        timeout: float = 45.0,
        enabled: bool = True,
    ) -> None:
        self.model = model or os.environ.get("PETSEC_AI_MODEL", DEFAULT_MODEL)
        self.base_url = base_url or os.environ.get("PETSEC_AI_BASE_URL", DEFAULT_BASE_URL)
        self.timeout = timeout
        self.budget = budget or Budget()
        self.last_error: str | None = None
        self.enabled = enabled
        self._client = client
        self._api_key = api_key
        if self._client is None and enabled:
            self._client = self._build_client()

    # -- infraestructura ------------------------------------------------
    def _build_client(self) -> Any:
        key = self._api_key or resolve_api_key()
        if not key:
            return None
        try:
            from openai import AsyncOpenAI
        except ImportError:  # pragma: no cover
            return None
        return AsyncOpenAI(api_key=key, base_url=self.base_url, timeout=self.timeout)

    @property
    def available(self) -> bool:
        return self._client is not None

    @property
    def status(self) -> str:
        if not self.enabled:
            return "IA: desactivada"
        if self._client is None:
            return "IA: sin conexión"
        if self.last_error:
            return f"IA: degradada ({self.last_error[:40]})"
        return f"IA: {self.model}"

    # -- llamada base ----------------------------------------------------
    async def _complete(self, messages: list[dict[str, str]], max_tokens: int = MIN_TOKENS) -> str:
        """Llama al modelo y devuelve texto no vacío (reintenta si viene truncado)."""
        if self._client is None:
            self.last_error = "sin API key"
            return ""

        attempts = 0
        tokens = max(MIN_TOKENS, max_tokens)
        last_reason = "sin respuesta"
        while attempts < 3:
            attempts += 1
            try:
                response = await self._client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    max_tokens=tokens,
                )
            except Exception as exc:  # noqa: BLE001 - la IA nunca debe romper la app
                self.last_error = type(exc).__name__
                if attempts < 3 and _is_transient(exc):
                    # Caída del proxy o timeout: se reintenta con espera corta.
                    await asyncio.sleep(min(2**attempts, 5))
                    continue
                return ""
            usage = getattr(response, "usage", None)
            self.budget.add(usage)
            choice = response.choices[0]
            finish = getattr(choice, "finish_reason", "")
            content = (getattr(choice.message, "content", None) or "").strip()
            if content and finish != "length":
                self.last_error = None
                return content
            last_reason = f"finish_reason={finish or '?'} contenido_vacio={not content}"
            tokens = min(MAX_TOKENS, tokens * 2)
        self.last_error = last_reason
        return ""

    @staticmethod
    def _context_message(context: str) -> str:
        """Contexto como prefijo estable (el proxy cachea prefijos)."""
        return f"CONTEXTO DE LA RED (snapshot estable):\n{context[:2000]}\n"

    # -- roles de alto nivel ---------------------------------------------
    async def analyze_cycle(
        self, diff_text: str, events: list[dict[str, Any]], context: str = ""
    ) -> str:
        """Resumen de 3 líneas sobre qué cambió en la red."""
        resumen = "\n".join(f"- {e.get('kind')}: {e}" for e in events[:10]) or "(sin eventos)"
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "system", "content": self._context_message(context)},
            {
                "role": "user",
                "content": (
                    "Estos son los cambios del último ciclo:\n"
                    f"{resumen}\n\n"
                    "Resumí en 3 líneas qué cambió y si hay algo que amerite atención."
                ),
            },
        ]
        return await self._complete(messages, max_tokens=MIN_TOKENS)

    async def explain_alert(self, event: dict[str, Any], context: str = "") -> str:
        """Diagnóstico y acción sugerida para una alerta."""
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "system", "content": self._context_message(context)},
            {
                "role": "user",
                "content": (
                    f"Alerta de seguridad: {json.dumps(event, ensure_ascii=False)}\n"
                    "Explicá en 3 líneas qué pasó, por qué importa "
                    "y qué haría yo para revisarlo."
                ),
            },
        ]
        return await self._complete(messages, max_tokens=MIN_TOKENS)

    async def diagnose_host(self, host: str, summary: str, context: str = "") -> str:
        """Interpreta el diagnóstico de un host (ping, traceroute, puertos)."""
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "system", "content": self._context_message(context)},
            {
                "role": "user",
                "content": (
                    f"Diagnóstico del host {host}:\n{summary}\n\n"
                    "Explicá en 3 líneas qué muestra este diagnóstico, si hay algo "
                    "que miraría y qué acción concreta seguiría."
                ),
            },
        ]
        return await self._complete(messages, max_tokens=MIN_TOKENS)

    async def explain_events(self, events: list[dict[str, Any]], context: str = "") -> str:
        """Explica un conjunto de eventos (un texto)."""
        if not events:
            return ""
        lines = "\n".join(
            f"- {e.get('kind')}: {json.dumps(e, ensure_ascii=False)}" for e in events[:8]
        )
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "system", "content": self._context_message(context)},
            {
                "role": "user",
                "content": (
                    f"Eventos nuevos en la red:\n{lines}\n\n"
                    "Resumí qué está pasando y qué requiere atención, en 3 líneas."
                ),
            },
        ]
        return await self._complete(messages, max_tokens=MIN_TOKENS)

    async def chat(self, question: str, context: str = "") -> str:
        """Respuesta conversacional sobre el estado de la red."""
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "system", "content": self._context_message(context)},
            {"role": "user", "content": question},
        ]
        return await self._complete(messages, max_tokens=MIN_TOKENS)

    async def stream_chat(self, question: str, context: str = "") -> AsyncIterator[str]:
        """Chat en streaming: va yielding texto a medida que el modelo responde."""
        if self._client is None or not self.enabled:
            return
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "system", "content": self._context_message(context)},
            {"role": "user", "content": question},
        ]
        try:
            stream = await self._client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=MIN_TOKENS,
                stream=True,
                stream_options={"include_usage": True},
            )
        except Exception as exc:  # noqa: BLE001
            self.last_error = type(exc).__name__
            return
        try:
            chunks = stream.__aiter__()
        except AttributeError:
            return
        try:
            async for chunk in chunks:
                usage = getattr(chunk, "usage", None)
                if usage is not None:
                    self.budget.add(usage)
                choices = getattr(chunk, "choices", None) or []
                if not choices:
                    continue
                delta = getattr(choices[0], "delta", None)
                piece = (getattr(delta, "content", None) or "") if delta else ""
                if not piece:
                    continue
                clean = strip_thinking(piece)
                if clean and clean != piece:
                    # El razonamiento vino en este fragmento: se descarta.
                    continue
                if clean:
                    yield clean
        except Exception as exc:  # noqa: BLE001
            self.last_error = type(exc).__name__

    async def daily_report(self, context: str = "") -> str:
        """Reporte ejecutivo de la red."""
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "system", "content": self._context_message(context)},
            {
                "role": "user",
                "content": (
                    "Escribí un reporte ejecutivo breve de la red: "
                    "estado, riesgos y 3 acciones sugeridas."
                ),
            },
        ]
        return await self._complete(messages, max_tokens=1200)
