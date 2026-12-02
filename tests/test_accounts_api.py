import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_services
from app.application.topic_guard import TopicGuard
from app.domain.interview import Interview
from app.main import app

PASSWORD = "Correct-horse-battery-staple-42"


def test_all_interview_routes_require_login(api_context):
    client = TestClient(app)
    for method, path, data in [
        ("GET", "/interviews", None),
        ("POST", "/interviews", {}),
        ("GET", "/interviews/unknown", None),
        ("GET", "/interviews/unknown/profile-quality", None),
        ("POST", "/interviews/unknown/questions", {"question": "Йогурты?"}),
        ("POST", "/interviews/unknown/questions/q/analytics", {}),
        ("POST", "/interviews/unknown/close", None),
        ("DELETE", "/interviews/unknown", None),
    ]:
        assert client.request(method, "/api/v1" + path, json=data).status_code == 401
        assert client.request(method, path, json=data).status_code == 401


def test_cookie_csrf_and_origin(api_context):
    client = TestClient(app)
    login = client.post(
        "/api/v1/auth/login", json={"username": "owner", "password": PASSWORD}
    )
    cookie = login.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert client.post("/api/v1/interviews", json={}).status_code == 403
    client.headers["X-CSRF-Token"] = login.json()["csrf_token"]
    assert (
        client.post(
            "/api/v1/interviews", json={}, headers={"Origin": "https://evil.example"}
        ).status_code
        == 403
    )
    assert client.post("/api/v1/interviews", json={}).status_code == 201
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_malformed_guard_response_fails_closed(api_context):
    from app.integrations.llm.base import ModelResponse

    class BrokenModel:
        async def generate(self, messages):
            return ModelResponse('{"decision":"allow"}', "bad", "test")

    get_services().topic_guard = TopicGuard(BrokenModel())
    client = api_context.owner_client
    created = client.post("/api/v1/interviews", json={}).json()
    result = client.post(
        f"/api/v1/interviews/{created['id']}/questions", json={"question": "Йогурты?"}
    )
    assert result.status_code == 503
    assert client.get(f"/api/v1/interviews/{created['id']}").json()["questions"] == []


def test_question_lease_blocks_second_author(api_context):
    from app.application.research_access import ResearchAccess

    client = api_context.owner_client
    created = client.post("/api/v1/interviews", json={}).json()
    access = ResearchAccess(api_context.accounts, get_services().storage)
    interview = asyncio.run(access.load(api_context.owner, created["id"]))
    with access.question_lease(api_context.owner, interview, 60):
        result = client.post(
            f"/api/v1/interviews/{created['id']}/questions",
            json={"question": "Йогурты?"},
        )
        assert result.status_code == 409
        assert (
            client.post(f"/api/v1/interviews/{created['id']}/close").status_code == 409
        )
        assert client.delete(f"/api/v1/interviews/{created['id']}").status_code == 409
    assert (
        client.post(
            f"/api/v1/interviews/{created['id']}/questions",
            json={"question": "Йогурты?"},
        ).status_code
        == 200
    )


def test_scoped_profiles_do_not_copy_other_research_documents(api_context, tmp_path):
    from app.application.generate_respondents import GenerateRespondents
    from app.application.start_interview import StartInterview
    from app.core.config import Settings
    from app.integrations.storage.memory import MemoryInterviewStorage
    from app.rules.profile_generation import generate_profiles

    task = tmp_path / "research"
    task.mkdir()
    (task / "skill.md").write_text("SECRET_CHEESE_DOCUMENT")
    (task / "response_categorization_framework.md").write_text("SECRET_OTHER_FRAMEWORK")
    profile = generate_profiles(1, seed=42)[0]
    profile["category_behavior"]["cheese"] = {"main_brand": "SECRET_CHEESE_BRAND"}
    profile["private_other_study"] = "SECRET_OTHER_STUDY"
    (task / "respondents.json").write_text(json.dumps([profile]))
    generic = tmp_path / "generic.md"
    generic.write_text("Generic respondent instructions")
    settings = Settings(
        _env_file=None, llm_provider="rules", skill_path=generic, docs_dir=task
    )
    start = StartInterview(
        MemoryInterviewStorage(), GenerateRespondents(settings), settings
    )
    interview = asyncio.run(
        start.execute(
            1,
            seed=42,
            scope={
                "id": "yogurt",
                "title": "Йогурты",
                "rules": "Только йогурты",
                "profile_keys": ["йогурты"],
            },
        )
    )
    assert "cheese" not in interview.respondents[0].profile["category_behavior"]
    assert "private_other_study" not in interview.respondents[0].profile
    assert "SECRET_" not in json.dumps(interview.provenance)
    assert "SECRET_" not in interview.task_snapshot.skill_text
    assert interview.task_snapshot.categorization_framework == ""


def test_close_reloads_after_lease_and_keeps_recent_question(api_context, monkeypatch):
    from app.application.research_access import ResearchAccess
    from app.domain.analysis import AnalysisResult, ChartData
    from app.domain.interview import QuestionRun

    client = api_context.owner_client
    created = client.post("/api/v1/interviews", json={}).json()
    original_load = ResearchAccess.load
    first = True

    async def load_with_completed_question(self, actor, interview_id):
        nonlocal first
        interview = await original_load(self, actor, interview_id)
        if first:
            first = False
            await self.storage.append_question(
                interview_id,
                QuestionRun(
                    "recent",
                    "Йогурты?",
                    [],
                    AnalysisResult("Новый ответ", ChartData("categorical", "Ответы")),
                ),
            )
        return interview

    monkeypatch.setattr(ResearchAccess, "load", load_with_completed_question)
    response = client.post(f"/api/v1/interviews/{created['id']}/close")
    assert response.status_code == 200
    assert [question["id"] for question in response.json()["questions"]] == ["recent"]


def test_why_question_uses_model_instead_of_repeating_brand_fact():
    from app.domain.respondent import Respondent
    from app.rules.direct_answers import resolve_direct_answer

    respondent = Respondent(
        "r1", {"category_behavior": {"йогурты": {"main_brand": "Любимый бренд"}}}
    )
    assert (
        resolve_direct_answer(respondent, "Почему выбираете этот бренд йогурта?")
        is None
    )
    assert (
        resolve_direct_answer(respondent, "Какой бренд йогурта покупаете?") is not None
    )


def test_public_registration_hashes_secrets_and_normalizes_username(api_context):
    client = TestClient(app)
    response = client.post(
        "/api/v1/auth/register",
        json={
            "username": " NewUser ",
            "password": PASSWORD,
        },
    )
    assert response.status_code == 201
    recovery = response.json()["recovery_code"]
    assert len(recovery) >= 32
    with api_context.accounts.db.connect() as db:
        user = db.execute("SELECT * FROM users WHERE username_key='newuser'").fetchone()
        assert user["platform_role"] == "user"
        assert user["password_hash"] != PASSWORD
        assert user["recovery_hash"] != recovery
        assert PASSWORD not in str(dict(user))
    assert (
        client.post(
            "/api/v1/auth/register",
            json={
                "username": "NEWUSER",
                "password": PASSWORD,
            },
        ).status_code
        == 409
    )
    session = client.post(
        "/api/v1/auth/login",
        json={
            "username": "NEWUSER",
            "password": PASSWORD,
        },
    )
    assert session.status_code == 200
    assert session.json()["topics"][0]["id"] == "yogurt"
    assert "companies" not in session.json()


@pytest.mark.parametrize("field", ["platform_role", "role", "invitation"])
def test_registration_cannot_choose_privileges(api_context, field):
    response = TestClient(app).post(
        "/api/v1/auth/register",
        json={
            "username": "hacker",
            "password": PASSWORD,
            field: "admin",
        },
    )
    assert response.status_code == 422


def test_password_recovery_rotates_key_and_revokes_sessions(api_context):
    accounts = api_context.accounts
    code = accounts.register("recoverable", PASSWORD)
    old_client = api_context.client_for("recoverable")
    client = TestClient(app)
    response = client.post(
        "/api/v1/auth/recover",
        json={
            "username": "recoverable",
            "password": "Replacement-password-42",
            "recovery_code": code,
        },
    )
    assert response.status_code == 200
    assert old_client.get("/api/v1/auth/me").status_code == 401
    assert (
        client.post(
            "/api/v1/auth/login",
            json={
                "username": "recoverable",
                "password": PASSWORD,
            },
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={
                "username": "recoverable",
                "password": "Replacement-password-42",
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/auth/recover",
            json={
                "username": "recoverable",
                "password": PASSWORD,
                "recovery_code": code,
            },
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/auth/recover",
            json={
                "username": "recoverable",
                "password": PASSWORD,
                "recovery_code": response.json()["recovery_code"],
            },
        ).status_code
        == 200
    )


@pytest.mark.parametrize("as_admin", [False, True])
def test_all_research_data_is_private_even_from_admin(api_context, as_admin):
    owner = api_context.owner_client
    created = owner.post("/api/v1/interviews", json={"respondent_count": 1}).json()
    question = owner.post(
        f"/api/v1/interviews/{created['id']}/questions",
        json={
            "question": "Как часто покупаете йогурт?",
        },
    ).json()
    other = (
        api_context.client_for("admin")
        if as_admin
        else api_context.add_user("other")[1]
    )
    assert other.get("/api/v1/interviews").json() == []
    for method, suffix, data in [
        ("GET", "", None),
        ("GET", "/profile-quality", None),
        ("POST", "/questions", {"question": "Йогурты?"}),
        ("POST", f"/questions/{question['id']}/analytics", {}),
        ("POST", "/close", None),
        ("DELETE", "", None),
    ]:
        for prefix in ("", "/api/v1"):
            response = other.request(
                method, f"{prefix}/interviews/{created['id']}{suffix}", json=data
            )
            assert response.status_code == 404, response.text
    assert owner.get(f"/api/v1/interviews/{created['id']}").status_code == 200
    assert owner.delete(f"/api/v1/interviews/{created['id']}").status_code == 204


def test_admin_management_is_restricted_and_block_revokes_sessions(api_context):
    client = api_context.owner_client
    assert client.get("/api/v1/admin").status_code == 403
    assert (
        client.put(
            f"/api/v1/admin/users/{api_context.admin.id}/active",
            json={
                "enabled": False,
            },
        ).status_code
        == 403
    )
    admin = api_context.client_for("admin")
    users = admin.get("/api/v1/admin").json()["users"]
    assert all(
        set(user) == {"id", "username", "platform_role", "active"} for user in users
    )
    assert (
        admin.put(
            f"/api/v1/admin/users/{api_context.admin.id}/active",
            json={
                "enabled": False,
            },
        ).status_code
        == 403
    )
    assert (
        admin.put(
            f"/api/v1/admin/users/{api_context.owner.id}/active",
            json={
                "enabled": False,
            },
        ).status_code
        == 200
    )
    assert client.get("/api/v1/auth/me").status_code == 401
    assert (
        TestClient(app)
        .post(
            "/api/v1/auth/login",
            json={
                "username": "owner",
                "password": PASSWORD,
            },
        )
        .status_code
        == 401
    )
    assert (
        admin.put(
            f"/api/v1/admin/users/{api_context.owner.id}/active",
            json={
                "enabled": True,
            },
        ).status_code
        == 200
    )
    assert client.get("/api/v1/auth/me").status_code == 401
    assert api_context.client_for("owner").get("/api/v1/auth/me").status_code == 200


def test_unowned_legacy_research_is_hidden(api_context):
    storage = get_services().storage
    asyncio.run(storage.save(Interview(id="legacy", respondents=[])))
    for client in (api_context.owner_client, api_context.client_for("admin")):
        assert client.get("/api/v1/interviews/legacy").status_code == 404
        assert not any(
            item["id"] == "legacy" for item in client.get("/api/v1/interviews").json()
        )


def test_logout_invalidates_cookie_session(api_context):
    client = api_context.owner_client
    cookie = client.cookies.get("pollmee_session")
    assert client.post("/api/v1/auth/logout").status_code == 200
    replay = TestClient(app)
    replay.cookies.set("pollmee_session", cookie)
    assert replay.get("/api/v1/auth/me").status_code == 401


def test_blocked_user_cannot_finish_inflight_question(api_context, monkeypatch):
    client = api_context.owner_client
    created = client.post("/api/v1/interviews", json={"respondent_count": 1}).json()
    generator = get_services().ask_question.answer_generator
    original = generator.generate

    async def block_then_generate(*args, **kwargs):
        with api_context.accounts.db.connect() as db:
            db.execute("UPDATE users SET active=0 WHERE id=?", (api_context.owner.id,))
        return await original(*args, **kwargs)

    monkeypatch.setattr(generator, "generate", block_then_generate)
    response = client.post(
        f"/api/v1/interviews/{created['id']}/questions",
        json={
            "question": "Как часто покупаете йогурт?",
        },
    )
    assert response.status_code == 401
    interview = asyncio.run(get_services().storage.get(created["id"]))
    assert interview.questions == []


def test_migration_archives_companies_and_preserves_research_owners(
    api_context, tmp_path
):
    from app.integrations.storage.database import Database

    path = tmp_path / "legacy.sqlite3"
    database = Database(path)
    database.migrate()
    with api_context.accounts.db.connect() as source, database.connect() as target:
        source.backup(target)
    with database.connect() as db:
        db.execute("DELETE FROM schema_migrations WHERE version=3")
        db.execute("CREATE TABLE companies(id TEXT PRIMARY KEY, name TEXT)")
        db.execute("INSERT INTO companies VALUES ('old-company','Old company')")
        db.execute(
            "CREATE TABLE memberships(user_id TEXT REFERENCES users(id), "
            "company_id TEXT REFERENCES companies(id), role TEXT)"
        )
        db.execute(
            "INSERT INTO memberships VALUES (?, 'old-company', 'owner')",
            (api_context.owner.id,),
        )
        db.execute(
            "CREATE TABLE member_topics(user_id TEXT, company_id TEXT, topic_id TEXT)"
        )
        db.execute(
            "CREATE TABLE company_topics(company_id TEXT REFERENCES companies(id), "
            "topic_id TEXT REFERENCES topics(id))"
        )
        db.execute("INSERT INTO company_topics VALUES ('old-company','yogurt')")
        db.execute(
            "CREATE TABLE invitations(id TEXT, "
            "company_id TEXT REFERENCES companies(id), "
            "role TEXT)"
        )
        db.execute("INSERT INTO invitations VALUES ('invite','old-company','editor')")
        for interview_id, owner_column, owner_payload in (
            ("owned", api_context.owner.id, api_context.owner.id),
            ("payload-owner", None, api_context.owner.id),
            ("unowned", None, None),
        ):
            db.execute(
                "INSERT INTO interviews(id,status,created_at,updated_at,"
                "payload,created_by) "
                "VALUES (?,'active','2026-01-01','2026-01-01',?,?)",
                (interview_id, json.dumps({"created_by": owner_payload}), owner_column),
            )
    database.migrate()
    database.migrate()
    with database.connect() as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        tables = {
            row[0]
            for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert not tables.intersection(
            {
                "companies",
                "memberships",
                "member_topics",
                "company_topics",
                "invitations",
            }
        )
        archives = db.execute(
            "SELECT source_table,payload FROM legacy_workspace_archives"
        ).fetchall()
        assert len(archives) == 5
        assert json.loads(dict(archives)["memberships"])[0]["role"] == "owner"
        owners = dict(db.execute("SELECT id,created_by FROM interviews"))
        assert owners == {
            "owned": api_context.owner.id,
            "payload-owner": api_context.owner.id,
            "unowned": None,
        }
        assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 2
        assert db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] >= 2


def test_auth_rate_limit_is_preserved(api_context):
    accounts = api_context.accounts
    for _ in range(20):
        accounts.throttle("test-ip", "unknown")
    from app.core.errors import AccessError

    with pytest.raises(AccessError) as error:
        accounts.throttle("test-ip", "unknown")
    assert error.value.status == 429
