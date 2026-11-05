"""Version the inputs of a research run without storing credentials."""

import hashlib
import json
from pathlib import Path
from typing import Any

from app.core.config import Settings


def fingerprint(value: object) -> str:
    serialized = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(serialized.encode()).hexdigest()


def code_versions() -> dict[str, str]:
    root = Path(__file__).resolve().parents[1]
    return {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for folder in (
            "rules", "prompts", "application", "integrations/llm", "integrations/docs"
        )
        for path in sorted((root / folder).glob("*.py"))
    }


def model_settings(settings: Settings) -> dict[str, Any]:
    provider = settings.llm_provider.strip().lower()
    result: dict[str, Any] = {"provider": provider}
    if provider == "ollama":
        result.update(
            model=settings.ollama_model,
            temperature=settings.ollama_temperature,
            timeout=settings.ollama_timeout,
        )
    elif provider in {"claude", "anthropic"}:
        result.update(
            model=settings.anthropic_model,
            temperature=settings.anthropic_temperature,
            max_tokens=settings.anthropic_max_tokens,
            timeout=settings.anthropic_timeout,
            api_version=settings.anthropic_api_version,
        )
    elif provider == "yandex":
        result.update(
            model=settings.yandex_model,
            max_output_tokens=512,
            timeout=settings.yandex_timeout,
        )
    elif provider == "gigachat":
        result.update(model=settings.gigachat_model, timeout=settings.gigachat_timeout)
    return result
