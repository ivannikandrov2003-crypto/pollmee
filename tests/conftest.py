import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.auth import get_accounts
from app.api.deps import get_services
from app.application.accounts import Accounts, Actor
from app.application.topic_guard import TopicGuard
from app.core.config import get_settings
from app.integrations.llm.base import Message, ModelResponse
from app.main import app

PASSWORD = "Correct-horse-battery-staple-42"


class GuardModel:
    def __init__(self, decision: str = "allow") -> None:
        self.decision = decision
        self.messages: list[list[Message]] = []

    async def generate(self, messages: list[Message]) -> ModelResponse:
        self.messages.append(messages)
        return ModelResponse(
            json.dumps({"decision": self.decision, "reason": "Проверка темы"}),
            "test-guard",
            "test",
        )


@dataclass
class ApiContext:
    accounts: Accounts
    admin: Actor
    owner: Actor
    owner_client: TestClient
    guard: GuardModel

    def client_for(self, username: str) -> TestClient:
        client = TestClient(app)
        response = client.post(
            "/api/v1/auth/login", json={"username": username, "password": PASSWORD}
        )
        assert response.status_code == 200, response.text
        client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
        return client

    def add_user(self, username: str) -> tuple[Actor, TestClient]:
        self.accounts.register(username, PASSWORD)
        token = self.accounts.login(username, PASSWORD)
        return self.accounts.actor(token), self.client_for(username)


@pytest.fixture
def api_context(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setenv("INTERVIEW_DATABASE_PATH", str(tmp_path / "accounts.sqlite3"))
    monkeypatch.setenv("LLM_PROVIDER", "rules")
    monkeypatch.setenv("NEURO_RESPONDENT_DOCS_DIR", "")
    for function in (get_settings, get_accounts, get_services):
        function.cache_clear()
    accounts = get_accounts()
    accounts.create_admin("admin", PASSWORD)
    admin = accounts.actor(accounts.login("admin", PASSWORD))
    accounts.register("owner", PASSWORD)
    owner = accounts.actor(accounts.login("owner", PASSWORD))
    guard = GuardModel()
    get_services().topic_guard = TopicGuard(guard)
    context = ApiContext(accounts, admin, owner, TestClient(app), guard)
    context.owner_client = context.client_for("owner")
    yield context
    for function in (get_settings, get_accounts, get_services):
        function.cache_clear()
