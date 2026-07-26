from dataclasses import dataclass

from app.core.errors import ExternalServiceError
from app.integrations.llm.base import Message, ModelResponse
from app.integrations.llm.http import post_json


@dataclass(slots=True, frozen=True)
class OllamaConfig:
    base_url: str
    model: str
    temperature: float = 0.7
    timeout: float = 120.0


class OllamaChatModel:
    def __init__(self, config: OllamaConfig) -> None:
        self.config = config

    async def generate(self, messages: list[Message]) -> ModelResponse:
        payload = await post_json(
            self.config.base_url.rstrip("/") + "/api/chat",
            {
                "model": self.config.model,
                "messages": messages,
                "stream": False,
                "options": {"temperature": self.config.temperature},
            },
            timeout=self.config.timeout,
        )
        message = payload.get("message", {})
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise ExternalServiceError("Ollama returned an empty response")
        return ModelResponse(
            content=content.strip(),
            model=str(payload.get("model") or self.config.model),
            provider="ollama",
        )
