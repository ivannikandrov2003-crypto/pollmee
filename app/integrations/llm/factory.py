from app.core.config import Settings
from app.integrations.llm.base import ChatModel
from app.integrations.llm.claude import ClaudeChatModel, ClaudeConfig
from app.integrations.llm.gigachat import GigaChatConfig, GigaChatModel
from app.integrations.llm.ollama import OllamaChatModel, OllamaConfig
from app.integrations.llm.yandex import YandexChatModel, YandexConfig


def create_chat_model(settings: Settings) -> ChatModel | None:
    provider = settings.llm_provider.strip().lower()
    if provider in {"", "none", "rules", "disabled"}:
        return None
    if provider == "ollama":
        return OllamaChatModel(
            OllamaConfig(
                settings.ollama_base_url,
                settings.ollama_model,
                settings.ollama_temperature,
                settings.ollama_timeout,
            )
        )
    if provider in {"claude", "anthropic", "omniroute"}:
        if not settings.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY is required")
        return ClaudeChatModel(
            ClaudeConfig(
                settings.anthropic_api_key,
                settings.anthropic_model,
                settings.anthropic_base_url,
                settings.anthropic_temperature,
                settings.anthropic_max_tokens,
                settings.anthropic_timeout,
                settings.anthropic_api_version,
            )
        )
    if provider == "yandex":
        if not settings.yandex_api_key or not settings.yandex_folder_id:
            raise ValueError("YANDEX_API_KEY and YANDEX_FOLDER_ID are required")
        return YandexChatModel(
            YandexConfig(
                settings.yandex_api_key,
                settings.yandex_folder_id,
                settings.yandex_model,
                settings.yandex_base_url,
                settings.yandex_timeout,
            )
        )
    if provider == "gigachat":
        if not settings.gigachat_authorization_key:
            raise ValueError("GIGACHAT_AUTHORIZATION_KEY is required")
        return GigaChatModel(
            GigaChatConfig(
                settings.gigachat_authorization_key,
                settings.gigachat_scope,
                settings.gigachat_model,
                settings.gigachat_base_url,
                settings.gigachat_auth_url,
                settings.gigachat_timeout,
            )
        )
    raise ValueError(f"Unsupported LLM_PROVIDER={settings.llm_provider!r}")
