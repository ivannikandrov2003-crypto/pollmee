import asyncio
import copy
import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.domain.analysis import AnalysisResult, ChartData, ChartPoint
from app.domain.answer import Answer
from app.domain.categorization import (
    CategorizationPlan,
    CategoryAssignment,
    CategoryDimension,
    CategoryOption,
)
from app.domain.interview import Interview, QuestionRun
from app.domain.respondent import Respondent
from app.domain.task import TaskData
from app.integrations.storage.sqlite import SQLiteInterviewStorage


def sample_interview() -> Interview:
    created_at = datetime(2026, 7, 26, 10, 30, tzinfo=UTC)
    return Interview(
        id="interview-1",
        respondents=[
            Respondent(
                id="respondent-1",
                profile={"name": "Анна", "preferences": {"format": "online"}},
            )
        ],
        task_dir="/tmp/research",
        questions=[
            QuestionRun(
                id="question-1",
                question="Как вы выбираете магазин?",
                answers=[
                    Answer(
                        respondent_id="respondent-1",
                        text="Смотрю на расположение и цены.",
                        source="llm",
                        latency_ms=42,
                        model="test-model",
                        provider="test-provider",
                        context={"selected": ["location", "prices"]},
                        categories=(
                            CategoryAssignment(
                                dimension_id="criteria",
                                category_id="price",
                                label="Цена",
                                confidence=0.91,
                            ),
                        ),
                    )
                ],
                analysis=AnalysisResult(
                    summary="Важны расположение и цены.",
                    chart=ChartData(
                        type="categorical",
                        title="Критерии",
                        points=[
                            ChartPoint(
                                respondent_id="respondent-1",
                                label="Цена",
                                value=1,
                            )
                        ],
                    ),
                    source="llm",
                    model="test-model",
                    provider="test-provider",
                ),
                categorization_plan=CategorizationPlan(
                    question_type="choice",
                    dimensions=(
                        CategoryDimension(
                            id="criteria",
                            label="Критерий",
                            mode="multi",
                            categories=(
                                CategoryOption(
                                    id="price",
                                    label="Цена",
                                    description="Упоминание стоимости",
                                ),
                            ),
                        ),
                    ),
                ),
                created_at=created_at + timedelta(minutes=1),
            )
        ],
        created_at=created_at,
        updated_at=created_at + timedelta(minutes=1),
    )


def test_persists_complete_interview_as_json(tmp_path: Path) -> None:
    database_path = tmp_path / "pollmee.sqlite3"
    interview = sample_interview()
    interview.title = "Исследование"
    interview.objective = "Проверить сохранение"
    interview.audience = "Тестовая аудитория"
    interview.seed = 42
    interview.provenance = {"profiles_sha256": "test-hash"}
    interview.task_snapshot = TaskData(
        directory=tmp_path, skill_text="Frozen instructions",
        categorization_framework="Frozen categories",
        profile_overlay={"test": True}, record_overlays=({"item": 1},),
    )
    interview.questions[0].provenance = {"llm_calls": [{"model": "test-model"}]}

    asyncio.run(SQLiteInterviewStorage(database_path).save(interview))
    restored = asyncio.run(SQLiteInterviewStorage(database_path).get(interview.id))

    assert restored == interview
    with sqlite3.connect(database_path) as connection:
        payload = connection.execute(
            "SELECT payload FROM interviews WHERE id = ?", (interview.id,)
        ).fetchone()
    assert payload is not None
    stored_document = json.loads(payload[0])
    assert stored_document["schema_version"] == 1
    assert stored_document["questions"][0]["answers"][0]["text"] == (
        "Смотрю на расположение и цены."
    )


def test_upserts_lists_and_deletes_interviews(tmp_path: Path) -> None:
    storage = SQLiteInterviewStorage(tmp_path / "pollmee.sqlite3")
    older = sample_interview()
    newer = sample_interview()
    newer.id = "interview-2"
    newer.updated_at += timedelta(hours=1)

    async def exercise_storage() -> None:
        await storage.save(older)
        await storage.save(newer)
        older.close()
        older.updated_at = older.created_at + timedelta(minutes=1)
        await storage.save(older)

        assert [item.id for item in await storage.list()] == [
            newer.id,
            older.id,
        ]
        restored = await storage.get(older.id)
        assert restored is not None
        assert restored.status == "closed"

        await storage.delete(older.id)
        assert await storage.get(older.id) is None

    asyncio.run(exercise_storage())


def test_concurrent_append_preserves_both_questions(tmp_path: Path) -> None:
    async def scenario() -> None:
        database_path = tmp_path / "pollmee.sqlite3"
        first_storage = SQLiteInterviewStorage(database_path)
        second_storage = SQLiteInterviewStorage(database_path)
        interview = sample_interview()
        first_run = interview.questions[0]
        second_run = copy.deepcopy(first_run)
        second_run.id = "question-2"
        interview.questions = []
        await first_storage.save(interview)
        await second_storage.get(interview.id)
        await asyncio.gather(
            first_storage.append_question(interview.id, first_run),
            second_storage.append_question(interview.id, second_run),
        )
        restored = await first_storage.get(interview.id)
        assert restored is not None
        assert {run.id for run in restored.questions} == {"question-1", "question-2"}

    asyncio.run(scenario())
