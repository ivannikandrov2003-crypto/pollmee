from dataclasses import dataclass

from app.core.errors import ExternalServiceError
from app.integrations.llm.base import Message, ModelResponse
from app.integrations.llm.http import post_json


@dataclass(slots=True, frozen=True)
class GigaChatConfig:
    authorization_key: str
    scope: str
    model: str
    base_url: str
    auth_url: str
    timeout: float = 60.0


class GigaChatModel:
    """GigaChat adapter accepting a pre-issued bearer token.

    OAuth token exchange is intentionally kept outside the product core. Set
    GIGACHAT_AUTHORIZATION_KEY to an access token or replace this adapter in DI.
    """

    def __init__(self, config: GigaChatConfig) -> None:
        self.config = config

    async def generate(self, messages: list[Message]) -> ModelResponse:
        payload = await post_json(
            self.config.base_url.rstrip("/") + "/chat/completions",
            {"model": self.config.model, "messages": messages, "stream": False},
            headers={"Authorization": f"Bearer {self.config.authorization_key}"},
            timeout=self.config.timeout,
        )
        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ExternalServiceError("GigaChat returned an invalid response")
        choice = choices[0]
        if not isinstance(choice, dict) or not isinstance(choice.get("message"), dict):
            raise ExternalServiceError("GigaChat returned an invalid response")
        content = choice["message"].get("content")
        if not isinstance(content, str) or not content.strip():
            raise ExternalServiceError("GigaChat returned an empty response")
        return ModelResponse(content.strip(), self.config.model, "gigachat")
