from dataclasses import dataclass

from app.core.errors import ExternalServiceError
from app.integrations.llm.base import Message, ModelResponse
from app.integrations.llm.http import post_json


@dataclass(slots=True, frozen=True)
class ClaudeConfig:
    api_key: str
    model: str
    base_url: str = "http://localhost:20128/v1"
    temperature: float = 0.7
    max_tokens: int = 1024
    timeout: float = 120.0
    api_version: str = "2023-06-01"


class ClaudeChatModel:
    """Anthropic Messages API adapter, including OmniRoute-compatible endpoints."""

    def __init__(self, config: ClaudeConfig) -> None:
        self.config = config

    async def generate(self, messages: list[Message]) -> ModelResponse:
        system = "\n\n".join(
            message["content"] for message in messages if message["role"] == "system"
        )
        conversation = [
            message for message in messages if message["role"] != "system"
        ]
        request_payload: dict[str, object] = {
            "model": self.config.model,
            "messages": conversation,
            "max_tokens": self.config.max_tokens,
            "temperature": self.config.temperature,
            "stream": False,
        }
        if system:
            request_payload["system"] = system

        payload = await post_json(
            self.config.base_url.rstrip("/") + "/messages",
            request_payload,
            headers={
                "x-api-key": self.config.api_key,
                "anthropic-version": self.config.api_version,
            },
            timeout=self.config.timeout,
        )

        blocks = payload.get("content")
        if not isinstance(blocks, list):
            raise ExternalServiceError("Claude returned an invalid response")
        content = "".join(
            block["text"]
            for block in blocks
            if isinstance(block, dict)
            and block.get("type") == "text"
            and isinstance(block.get("text"), str)
        ).strip()
        if not content:
            raise ExternalServiceError("Claude returned an empty response")
        return ModelResponse(
            content,
            str(payload.get("model") or self.config.model),
            "claude",
        )
