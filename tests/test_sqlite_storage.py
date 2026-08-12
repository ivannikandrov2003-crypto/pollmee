import asyncio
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
