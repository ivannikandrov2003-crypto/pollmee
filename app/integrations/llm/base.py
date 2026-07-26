from dataclasses import dataclass
from typing import Protocol

Message = dict[str, str]


@dataclass(slots=True, frozen=True)
class ModelResponse:
    content: str
    model: str
    provider: str


class ChatModel(Protocol):
    async def generate(self, messages: list[Message]) -> ModelResponse: ...
