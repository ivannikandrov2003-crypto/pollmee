import asyncio

import pytest

from app.core.config import Settings
from app.integrations.llm import claude
from app.integrations.llm.claude import ClaudeChatModel, ClaudeConfig
from app.integrations.llm.factory import create_chat_model


def test_claude_uses_anthropic_messages_api(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    async def fake_post_json(
        url: str,
        payload: dict[str, object],
        *,
        headers: dict[str, str] | None = None,
        timeout: float = 60,
    ) -> dict[str, object]:
        captured.update(
            url=url,
            payload=payload,
            headers=headers or {},
            timeout=timeout,
        )
        return {
            "model": "kr/claude-sonnet-4.5",
            "content": [
                {"type": "text", "text": "Ответ "},
                {"type": "text", "text": "респондента"},
            ],
        }

    monkeypatch.setattr(claude, "post_json", fake_post_json)
    model = ClaudeChatModel(
        ClaudeConfig(
            api_key="secret",
            model="kr/claude-sonnet-4.5",
            base_url="http://localhost:20128/v1/",
        )
    )

    response = asyncio.run(
        model.generate(
            [
                {"role": "system", "content": "Инструкция"},
                {"role": "user", "content": "Вопрос"},
            ]
        )
    )

    assert captured["url"] == "http://localhost:20128/v1/messages"
    assert captured["payload"] == {
        "model": "kr/claude-sonnet-4.5",
        "messages": [{"role": "user", "content": "Вопрос"}],
        "max_tokens": 1024,
        "temperature": 0.7,
        "stream": False,
        "system": "Инструкция",
    }
    assert captured["headers"] == {
        "x-api-key": "secret",
        "anthropic-version": "2023-06-01",
    }
    assert response.content == "Ответ респондента"
    assert response.provider == "claude"


@pytest.mark.parametrize("provider", ["claude", "anthropic", "omniroute"])
def test_factory_creates_claude_model_for_supported_aliases(provider: str) -> None:
    settings = Settings(
        llm_provider=provider,
        anthropic_api_key="secret",
        anthropic_base_url="http://localhost:20128/v1",
    )

    assert isinstance(create_chat_model(settings), ClaudeChatModel)


def test_factory_requires_anthropic_api_key() -> None:
    settings = Settings(llm_provider="claude", anthropic_api_key="")

    with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
        create_chat_model(settings)
