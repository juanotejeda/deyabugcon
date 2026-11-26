"""Tests del cerebro IA: reintentos, presupuesto y degradación."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from petsec.pet import brain as brain_mod
from petsec.pet.brain import Brain, Budget, resolve_api_key


@dataclass
class FakeUsage:
    prompt_tokens: int = 10
    completion_tokens: int = 5
    completion_tokens_details: object = None


class FakeChoice:
    def __init__(self, content: str | None, finish_reason: str = "stop") -> None:
        self.message = type("Msg", (), {"content": content})()
        self.finish_reason = finish_reason


class FakeResponse:
    def __init__(
        self, content: str | None, finish_reason: str = "stop", usage: FakeUsage | None = None
    ) -> None:
        self.choices = [FakeChoice(content, finish_reason)]
        self.usage = usage or FakeUsage()


class FakeCompletions:
    def __init__(self, responses: list[FakeResponse]) -> None:
        self.responses = list(responses)
        self.calls: list[dict] = []

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        if len(self.responses) > 1:
            return self.responses.pop(0)
        return self.responses[0]


class FakeClient:
    def __init__(self, responses: list[FakeResponse]) -> None:
        self.chat = type("Chat", (), {"completions": FakeCompletions(responses)})()


async def test_chat_returns_content() -> None:
    client = FakeClient([FakeResponse("hola")])
    brain = Brain(client=client)
    assert await brain.chat("¿qué tal?") == "hola"
    assert brain.budget.prompt_tokens == 10


async def test_empty_answer_is_retried_with_more_tokens() -> None:
    client = FakeClient([FakeResponse(None, "length"), FakeResponse("ahora sí")])
    brain = Brain(client=client)
    answer = await brain.chat("pregunta")
    assert answer == "ahora sí"
    assert len(client.chat.completions.calls) == 2
    assert client.chat.completions.calls[0]["max_tokens"] >= 800
    assert (
        client.chat.completions.calls[1]["max_tokens"]
        > client.chat.completions.calls[0]["max_tokens"]
    )


async def test_budget_counts_reasoning_tokens() -> None:
    details = type("D", (), {"reasoning_tokens": 7})()
    usage = FakeUsage(prompt_tokens=1, completion_tokens=2, completion_tokens_details=details)
    brain = Brain(client=FakeClient([FakeResponse("ok", usage=usage)]))
    await brain.chat("x")
    assert brain.budget.reasoning_tokens == 7
    assert brain.budget.total == 3


async def test_network_error_degrades_gracefully() -> None:
    class Boom:
        class chat:
            class completions:
                @staticmethod
                async def create(**kwargs):
                    raise RuntimeError("proxy caído")

    brain = Brain(client=Boom())
    assert await brain.chat("hola") == ""
    assert brain.last_error == "RuntimeError"
    assert brain.available is True


async def test_brain_without_client_is_in_silent_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PETSEC_AI_API_KEY", raising=False)
    monkeypatch.setattr(brain_mod, "resolve_api_key", lambda: None)
    brain = Brain()
    assert brain.available is False
    assert await brain.chat("hola") == ""


def test_resolve_api_key_prefers_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PETSEC_AI_API_KEY", "sk-test")
    assert resolve_api_key() == "sk-test"


def test_budget_to_dict_shape() -> None:
    budget = Budget({"prompt_tokens": 1, "completion_tokens": 2, "reasoning_tokens": 3})
    assert budget.to_dict() == {
        "prompt_tokens": 1,
        "completion_tokens": 2,
        "reasoning_tokens": 3,
    }


def test_strip_thinking_removes_reasoning() -> None:
    from petsec.pet.brain import strip_thinking

    assert strip_thinking("<think>razonamiento</think>respuesta") == "respuesta"
    assert strip_thinking("<think>sin cerrar") == ""
    assert strip_thinking("respuesta normal") == "respuesta normal"


async def test_stream_chat_yields_clean_pieces() -> None:
    class FakeStream:
        def __init__(self) -> None:
            self.chunks = [
                type(
                    "C",
                    (),
                    {
                        "choices": [
                            type(
                                "Ch",
                                (),
                                {"delta": type("D", (), {"content": "<think>x</think>hola"})()},
                            )()
                        ],
                        "usage": None,
                    },
                )(),
                type(
                    "C",
                    (),
                    {
                        "choices": [
                            type("Ch", (), {"delta": type("D", (), {"content": " mundo"})()})()
                        ],
                        "usage": None,
                    },
                )(),
            ]

        def __aiter__(self):
            async def gen():
                for chunk in self.chunks:
                    yield chunk

            return gen()

    class StreamCompletions:
        async def create(self, **kwargs):
            return FakeStream()

    client = type("C", (), {"chat": type("Ch", (), {"completions": StreamCompletions()})()})()
    brain = Brain(client=client)
    pieces = [piece async for piece in brain.stream_chat("hola")]
    assert pieces == [" mundo"]
