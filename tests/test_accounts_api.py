import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_services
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
        ("POST", "/interviews/unknown/questions", {"question": "Товары для дома?"}),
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


def test_question_lease_blocks_second_author(api_context):
    from app.application.research_access import ResearchAccess

    client = api_context.owner_client
    created = client.post("/api/v1/interviews", json={}).json()
    access = ResearchAccess(api_context.accounts, get_services().storage)
    interview = asyncio.run(access.load(api_context.owner, created["id"]))
    with access.question_lease(api_context.owner, interview, 60):
        result = client.post(
            f"/api/v1/interviews/{created['id']}/questions",
            json={"question": "Товары для дома?"},
        )
        assert result.status_code == 409
        assert (
            client.post(f"/api/v1/interviews/{created['id']}/close").status_code == 409
        )
        assert client.delete(f"/api/v1/interviews/{created['id']}").status_code == 409
    assert (
        client.post(
            f"/api/v1/interviews/{created['id']}/questions",
            json={"question": "Товары для дома?"},
        ).status_code
        == 200
    )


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
                    "Товары для дома?",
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
        "r1",
        {"category_behavior": {"товары для дома": {"main_brand": "Любимый бренд"}}},
    )
    assert (
        resolve_direct_answer(
            respondent, "Почему выбираете этот бренд товара для дома?"
        )
        is None
    )
    assert (
        resolve_direct_answer(respondent, "Какой бренд товара для дома покупаете?")
        is not None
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
    assert "topics" not in session.json()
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
            "question": "Как часто покупаете товар для дома?",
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
        ("POST", "/questions", {"question": "Товары для дома?"}),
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
            "question": "Как часто покупаете товар для дома?",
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
        db.execute(
            "INSERT INTO topics VALUES ('household','Товары для дома','Rules','[]',1)"
        )
        db.execute("INSERT INTO company_topics VALUES ('old-company','household')")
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


def test_survey_and_questions_work_without_a_product_topic(api_context):
    client = api_context.owner_client
    created = client.post(
        "/api/v1/interviews",
        json={
            "respondent_count": 2,
            "seed": 42,
        },
    )
    assert created.status_code == 201
    interview = created.json()
    assert interview["topic_id"] is None
    assert interview["topic_title"] == ""
    for respondent in interview["respondents"]:
        categories = respondent["profile"].get("category_behavior", {})
        assert not {"yogurt", "йогурты"}.intersection(categories)
    run = client.post(
        f"/api/v1/interviews/{interview['id']}/questions",
        json={
            "question": "Какие книги вы предпочитаете читать?",
        },
    )
    assert run.status_code == 200, run.text
    assert len(run.json()["answers"]) == 2
    history = client.get("/api/v1/interviews").json()
    assert history[0]["id"] == interview["id"]
    assert len(history[0]["questions"]) == 1
    question_id = run.json()["id"]
    analytics = client.post(
        f"/api/v1/interviews/{interview['id']}/questions/{question_id}/analytics",
        json={},
    )
    assert analytics.status_code == 200


def test_yogurt_dataset_migration_keeps_chat_and_other_profile_fields(api_context):
    from app.domain.analysis import AnalysisResult, ChartData
    from app.domain.interview import QuestionRun
    from app.domain.respondent import Respondent
    from app.domain.task import TaskData

    storage = get_services().storage
    profile = {
        "social_demographics": {"age": 35},
        "psychographics": {"price_sensitivity": "высокая"},
        "category_behavior": {
            "йогурты": {"main_brand": "Old product data"},
            "товары для дома": {"main_brand": "Existing household data"},
        },
    }
    interview = Interview(
        id="old-product-chat",
        respondents=[Respondent("r1", profile)],
        created_by=api_context.owner.id,
        topic_id="yogurt",
        topic_snapshot={"id": "yogurt", "rules": "Old topic rules"},
        task_snapshot=TaskData(skill_text="Old topic rules"),
        questions=[
            QuestionRun(
                "old-question",
                "Сколько вам лет?",
                [],
                AnalysisResult(
                    "Сохранённая сводка", ChartData("categorical", "Ответы")
                ),
            )
        ],
    )
    asyncio.run(storage.save(interview))
    db = api_context.accounts.db
    with db.connect() as connection:
        connection.execute("DELETE FROM schema_migrations WHERE version=4")
        connection.execute(
            "INSERT INTO topics VALUES ('yogurt','Йогурты','Old topic rules','[]',1)"
        )
    db.migrate()
    db.migrate()
    response = api_context.owner_client.get("/api/v1/interviews/old-product-chat")
    assert response.status_code == 200
    migrated = response.json()
    assert migrated["topic_id"] is None
    assert migrated["topic_title"] == ""
    clean_profile = migrated["respondents"][0]["profile"]
    assert clean_profile["psychographics"] == profile["psychographics"]
    assert clean_profile["category_behavior"] == {
        "товары для дома": {"main_brand": "Existing household data"},
    }
    assert migrated["questions"][0]["question"] == "Сколько вам лет?"
    assert migrated["questions"][0]["analysis"]["summary"] == "Сохранённая сводка"
    persisted = asyncio.run(storage.get(interview.id))
    assert persisted.task_snapshot is None
    with db.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM topics").fetchone()[0] == 0
