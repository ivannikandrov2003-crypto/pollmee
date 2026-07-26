from dataclasses import dataclass

from app.core.errors import ExternalServiceError
from app.integrations.llm.base import Message, ModelResponse
from app.integrations.llm.http import post_json


@dataclass(slots=True, frozen=True)
class YandexConfig:
    api_key: str
    folder_id: str
    model: str
    base_url: str
    timeout: float = 60.0


class YandexChatModel:
    def __init__(self, config: YandexConfig) -> None:
        self.config = config

    async def generate(self, messages: list[Message]) -> ModelResponse:
        system = "\n".join(
            item["content"] for item in messages if item["role"] == "system"
        )
        user = "\n".join(
            item["content"] for item in messages if item["role"] != "system"
        )
        model_uri = f"gpt://{self.config.folder_id}/{self.config.model}"
        payload = await post_json(
            self.config.base_url.rstrip("/") + "/responses",
            {
                "model": model_uri,
                "instructions": system,
                "input": user,
                "max_output_tokens": 512,
            },
            headers={
                "Authorization": f"Bearer {self.config.api_key}",
                "OpenAI-Project": self.config.folder_id,
            },
            timeout=self.config.timeout,
        )
        content = payload.get("output_text")
        if not isinstance(content, str) or not content.strip():
            raise ExternalServiceError("Yandex AI returned an empty response")
        return ModelResponse(
            content.strip(), str(payload.get("model") or model_uri), "yandex"
        )
