import pytest
from fastapi.testclient import TestClient

from app.api.dto import interview as interview_dto_module
from app.main import app
from app.rules import profile_quality

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_storage(api_context):
    global client
    client = api_context.owner_client


def test_interview_lifecycle() -> None:
    created = client.post("/interviews", json={"respondent_count": 3, "seed": 42})
    assert created.status_code == 201
    interview = created.json()
    assert interview["status"] == "active"
    assert interview["respondent_count"] == 3
    assert len(interview["respondents"]) == 3

    response = client.post(
        f"/interviews/{interview['id']}/questions",
        json={"question": "Какой магазин вы обычно выбираете?"},
    )
    assert response.status_code == 200
    run = response.json()
    assert len(run["answers"]) == 3
    assert run["analysis"]["summary"]
    assert run["analysis"]["chart"]["type"] == "categorical"

    current = client.get(f"/interviews/{interview['id']}")
    assert current.status_code == 200
    assert len(current.json()["questions"]) == 1

    deleted = client.delete(f"/interviews/{interview['id']}")
    assert deleted.status_code == 204
    assert client.get(f"/interviews/{interview['id']}").status_code == 404


def test_versioned_api_uses_the_same_contract() -> None:
    response = client.post(
        "/api/v1/interviews", json={"respondent_count": 1, "seed": 1}
    )
    assert response.status_code == 201
    assert response.json()["respondent_count"] == 1


def test_interview_history_keeps_closed_sessions() -> None:
    created = client.post(
        "/api/v1/interviews", json={"respondent_count": 1, "seed": 7}
    ).json()

    closed = client.post(f"/api/v1/interviews/{created['id']}/close")
    assert closed.status_code == 200
    assert closed.json()["status"] == "closed"

    history = client.get("/api/v1/interviews")
    assert history.status_code == 200
    archived = next(item for item in history.json() if item["id"] == created["id"])
    assert archived["status"] == "closed"

    rejected = client.post(
        f"/api/v1/interviews/{created['id']}/questions",
        json={"question": "Этот вопрос уже нельзя задать?"},
    )
    assert rejected.status_code == 409


def test_health() -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_research_brief_seed_and_pool_survive_questions_and_reopening() -> None:
    created = client.post(
        "/api/v1/interviews",
        json={
            "respondent_count": 3,
            "title": "Проверка",
            "objective": "Цель",
            "audience": "Описание",
        },
    )
    assert created.status_code == 201
    interview = created.json()
    assert isinstance(interview["seed"], int)
    assert interview["title"] == "Проверка"
    repeated = client.post(
        "/api/v1/interviews",
        json={
            "respondent_count": 3,
            "seed": interview["seed"],
        },
    ).json()
    assert repeated["respondents"] == interview["respondents"]
    for question in ("Сколько вам лет?", "Где живете?"):
        result = client.post(
            f"/api/v1/interviews/{interview['id']}/questions",
            json={"question": question},
        )
        assert result.status_code == 200
        assert result.json()["provenance"]["seed"] == interview["seed"]
    reopened = client.get(f"/api/v1/interviews/{interview['id']}").json()
    assert reopened["respondents"] == interview["respondents"]
    assert reopened["audience"] == "Описание"
    assert len(reopened["questions"]) == 2


def test_quality_and_question_analytics_are_available() -> None:
    interview = client.post(
        "/api/v1/interviews", json={"respondent_count": 3, "seed": 42}
    ).json()
    quality = client.get(f"/api/v1/interviews/{interview['id']}/profile-quality")
    assert quality.status_code == 200
    assert quality.json()["status"] == "pass"

    run = client.post(
        f"/api/v1/interviews/{interview['id']}/questions",
        json={"question": "Какой магазин вы обычно выбираете?"},
    ).json()
    analytics = client.post(
        f"/api/v1/interviews/{interview['id']}/questions/{run['id']}/analytics",
        json={
            "filters": {"work_format": ["офис"]},
            "cross_tab_field": "age_group",
            "compare_field": "work_format",
        },
    )
    assert analytics.status_code == 200
    payload = analytics.json()
    assert payload["selected_respondents"] <= payload["total_respondents"]
    assert "work_format" in payload["filter_options"]
    assert payload["cross_table"]["field"] == "age_group"

    unfiltered = client.post(
        f"/api/v1/interviews/{interview['id']}/questions/{run['id']}/analytics",
        json={"compare_field": "work_format"},
    )
    assert unfiltered.status_code == 200
    segments = unfiltered.json()["comparison"]["segments"]
    assert sum(segment["respondent_count"] for segment in segments) == 3
    for segment in segments:
        assert segment["categories"]
        assert segment["deltas_pp"] == {
            category["label"]: category["delta_pp"]
            for category in segment["categories"]
        }
        assert {key for key in segment["categories"][0]} == {
            "label",
            "share_pct",
            "baseline_pct",
            "delta_pp",
        }


def test_reopening_verified_profiles_skips_validation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created = client.post("/api/v1/interviews", json={"respondent_count": 3})
    assert created.status_code == 201
    interview = created.json()

    def unexpected_validation(profile: object) -> None:
        pytest.fail(f"Stored profile was revalidated: {profile!r}")

    monkeypatch.setattr(interview_dto_module, "validate_profile", unexpected_validation)
    monkeypatch.setattr(profile_quality, "validate_profile", unexpected_validation)
    url = f"/api/v1/interviews/{interview['id']}"
    reopened = client.get(url)
    assert reopened.status_code == 200
    assert reopened.json()["respondents"] == interview["respondents"]
    quality = client.get(f"{url}/profile-quality")
    assert quality.status_code == 200
    assert quality.json()["status"] == "pass"
    assert sum(quality.json()["distributions"]["age_group"].values()) == 3
