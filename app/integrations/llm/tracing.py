"""Capture the exact LLM inputs separately for each concurrent question run."""

import copy
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from app.integrations.llm.base import ChatModel, Message, ModelResponse

_calls: ContextVar[list[dict[str, Any]] | None] = ContextVar("llm_calls", default=None)


@contextmanager
def capture_calls() -> Iterator[list[dict[str, Any]]]:
    calls: list[dict[str, Any]] = []
    token = _calls.set(calls)
    try:
        yield calls
    finally:
        _calls.reset(token)


class TracedChatModel:
    def __init__(self, model: ChatModel) -> None:
        self.model = model

    async def generate(self, messages: list[Message]) -> ModelResponse:
        request = copy.deepcopy(messages)
        response = await self.model.generate(messages)
        calls = _calls.get()
        if calls is not None:
            calls.append(
                {
                    "messages": request,
                    "response": response.content,
                    "model": response.model,
                    "provider": response.provider,
                }
            )
        return response
