import asyncio
import json
from pathlib import Path

import pytest

from app.application.analyze_answers import AnalyzeAnswers
from app.application.answer_generator import AnswerGenerator
from app.application.ask_question import AskQuestion
from app.application.categorize_answers import CategorizeAnswers
from app.application.generate_respondents import GenerateRespondents
from app.application.provenance import model_settings
from app.application.start_interview import StartInterview
from app.core.config import Settings
from app.core.errors import InvalidInterviewStateError
from app.integrations.llm.base import Message, ModelResponse
from app.integrations.llm.tracing import TracedChatModel, capture_calls
from app.integrations.storage.memory import MemoryInterviewStorage


def settings_for(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        docs_dir=None,
        respondents_path=tmp_path / "missing.json",
        skill_path=tmp_path / "skill.md",
        llm_provider="rules",
    )


def test_random_seed_is_saved_and_can_reproduce_the_pool(tmp_path: Path) -> None:
    async def scenario() -> None:
        settings = settings_for(tmp_path)
        start = StartInterview(
            MemoryInterviewStorage(), GenerateRespondents(settings), settings
        )
        first = await start.execute(8)
        second = await start.execute(8)
        repeated = await start.execute(8, seed=first.seed)
        assert first.seed is not None
        assert first.seed != second.seed
        assert first.respondents != second.respondents
        assert first.respondents == repeated.respondents
        assert first.provenance["profiles_sha256"] == (
            repeated.provenance["profiles_sha256"]
        )
        assert first.provenance["versions"]["rules/profile_generation.py"]

    asyncio.run(scenario())


def test_questions_keep_pool_and_task_snapshot(tmp_path: Path) -> None:
    async def scenario() -> None:
        settings = settings_for(tmp_path)
        task = tmp_path / "task"
        task.mkdir()
        (task / "skill.md").write_text("original instructions")
        storage = MemoryInterviewStorage()
        start = StartInterview(storage, GenerateRespondents(settings), settings)
        interview = await start.execute(
            3, seed=42, task_dir=str(task), title="Test", objective="Goal"
        )
        (task / "skill.md").write_text("changed instructions")
        ask = AskQuestion(
            storage, AnswerGenerator(None), CategorizeAnswers(None),
            AnalyzeAnswers(), concurrency=2, skill_path=settings.skill_path,
        )
        runs = await asyncio.gather(
            ask.execute(interview.id, "Какой ваш возраст?"),
            ask.execute(interview.id, "Где живете?"),
        )
        current = await storage.get(interview.id)
        assert current is not None
        assert current.respondents == interview.respondents
        assert current.title == "Test"
        assert current.objective == "Goal"
        assert len(current.questions) == 2
        for run in runs:
            assert run.provenance["skill_text"] == "original instructions"
            assert run.provenance["seed"] == 42
            assert [answer.respondent_id for answer in run.answers] == [
                item.id for item in interview.respondents
            ]

        current.close()
        await storage.save(current)
        with pytest.raises(InvalidInterviewStateError):
            await storage.append_question(current.id, runs[0])

    asyncio.run(scenario())


class FrameworkModel:
    async def generate(self, messages: list[Message]) -> ModelResponse:
        system = messages[0]["content"]
        if "проектируешь" in system:
            content = json.dumps({
                "question_type": "age",
                "dimensions": [{
                    "id": "age", "label": "Возраст", "mode": "single",
                    "categories": [{"id": "adult", "label": "Взрослый"}],
                }],
            })
        elif "Классифицируй" in system:
            content = json.dumps({"answers": [{
                "respondent_id": "respondent_001",
                "categories": [{
                    "dimension_id": "age", "category_ids": ["adult"],
                }],
            }]})
        else:
            content = "Получен ответ взрослого респондента."
        return ModelResponse(content, "test-model", "test")


def test_framework_is_used_and_actual_model_calls_are_saved(tmp_path: Path) -> None:
    async def scenario() -> None:
        settings = settings_for(tmp_path)
        task = tmp_path / "task"
        task.mkdir()
        (task / "response_categorization_framework.md").write_text("Взрослый")
        storage = MemoryInterviewStorage()
        interview = await StartInterview(
            storage, GenerateRespondents(settings), settings
        ).execute(1, seed=42, task_dir=str(task))
        model = TracedChatModel(FrameworkModel())
        run = await AskQuestion(
            storage, AnswerGenerator(model), CategorizeAnswers(model),
            AnalyzeAnswers(model), concurrency=1, skill_path=settings.skill_path,
            model_config={"provider": "test", "model": "test-model"},
        ).execute(interview.id, "Какой ваш возраст?")
        assert run.categorization_plan is not None
        assert run.categorization_plan.question_type == "age"
        assert run.answers[0].categories[0].category_id == "adult"
        calls = run.provenance["llm_calls"]
        assert len(calls) == 3  # plan, classification, summary; age is a direct fact
        assert "Взрослый" in calls[0]["messages"][1]["content"]
        assert all(call["model"] == "test-model" for call in calls)
        assert calls[1]["response"]

    asyncio.run(scenario())


def test_model_traces_do_not_mix_between_concurrent_questions() -> None:
    async def scenario() -> None:
        model = TracedChatModel(FrameworkModel())

        async def run(question: str) -> list[str]:
            with capture_calls() as calls:
                await asyncio.sleep(0)
                await model.generate([{"role": "system", "content": question}])
            return [call["messages"][0]["content"] for call in calls]

        assert await asyncio.gather(run("first"), run("second")) == [
            ["first"], ["second"],
        ]

    asyncio.run(scenario())


def test_model_settings_never_expose_credentials() -> None:
    settings = Settings(
        _env_file=None, llm_provider="yandex", yandex_api_key="secret-key",
        gigachat_authorization_key="secret-token",
    )
    snapshot = json.dumps(model_settings(settings))
    assert "secret" not in snapshot
    assert settings.yandex_model in snapshot


def test_invalid_framework_plan_does_not_create_arbitrary_categories(
    tmp_path: Path,
) -> None:
    class InvalidPlanModel:
        async def generate(self, messages: list[Message]) -> ModelResponse:
            return ModelResponse("Not a plan", "test", "test")

    async def scenario() -> None:
        settings = settings_for(tmp_path)
        task = tmp_path / "task"
        task.mkdir()
        (task / "response_categorization_framework.md").write_text("Only my labels")
        storage = MemoryInterviewStorage()
        interview = await StartInterview(
            storage, GenerateRespondents(settings), settings
        ).execute(1, seed=42, task_dir=str(task))
        model = TracedChatModel(InvalidPlanModel())
        run = await AskQuestion(
            storage, AnswerGenerator(model), CategorizeAnswers(model),
            AnalyzeAnswers(model), concurrency=1, skill_path=settings.skill_path,
        ).execute(interview.id, "Сколько вам лет?")
        assert run.categorization_plan is None
        assert run.answers[0].categories == ()
        assert run.provenance["uncategorized_respondents"] == 1
        assert len(run.provenance["llm_calls"]) == 2  # invalid plan and summary

    asyncio.run(scenario())
