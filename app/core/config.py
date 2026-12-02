from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "pollmee"
    api_prefix: str = "/api/v1"
    frontend_origins_raw: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        validation_alias="FRONTEND_ORIGINS",
    )
    data_dir: Path = Path("data")
    database_path: Path = Field(
        default=Path("data/pollmee.sqlite3"),
        validation_alias="INTERVIEW_DATABASE_PATH",
    )
    respondents_path: Path = Path("data/respondents.json")
    skill_path: Path = Path("data/skill.md")
    docs_dir: Path | None = Field(
        default=None, validation_alias="NEURO_RESPONDENT_DOCS_DIR"
    )
    llm_provider: str = "ollama"
    category_provider: str = "rules"
    session_cookie: str = "pollmee_session"
    session_secure: bool = False
    session_hours: int = Field(default=24, ge=1, le=720)
    question_timeout: int = Field(default=600, ge=30, le=3600)
    answer_concurrency: int = Field(
        default=4, ge=1, le=100, validation_alias="CHAT_ANSWER_CONCURRENCY"
    )

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "gpt-oss:20b"
    ollama_temperature: float = 0.7
    ollama_timeout: float = Field(default=120.0, gt=0)

    anthropic_api_key: str = ""
    anthropic_model: str = "kr/claude-sonnet-4.5"
    anthropic_base_url: str = "http://localhost:20128/v1"
    anthropic_temperature: float = 0.7
    anthropic_max_tokens: int = Field(default=1024, ge=1)
    anthropic_timeout: float = Field(default=120.0, gt=0)
    anthropic_api_version: str = "2023-06-01"

    yandex_api_key: str = ""
    yandex_folder_id: str = ""
    yandex_model: str = "aliceai-llm/latest"
    yandex_base_url: str = "https://ai.api.cloud.yandex.net/v1"
    yandex_timeout: float = Field(default=60.0, gt=0)

    gigachat_authorization_key: str = ""
    gigachat_scope: str = "GIGACHAT_API_PERS"
    gigachat_model: str = "GigaChat"
    gigachat_base_url: str = "https://gigachat.devices.sberbank.ru/api/v1"
    gigachat_auth_url: str = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
    gigachat_timeout: float = Field(default=60.0, gt=0)
    gigachat_verify_ssl: bool = True

    @field_validator("docs_dir", mode="before")
    @classmethod
    def empty_docs_dir_is_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        populate_by_name=True,
    )

    @property
    def frontend_origins(self) -> list[str]:
        return [
            item.strip()
            for item in self.frontend_origins_raw.split(",")
            if item.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
