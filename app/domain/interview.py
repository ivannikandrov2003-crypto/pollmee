from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

from app.domain.analysis import AnalysisResult
from app.domain.answer import Answer
from app.domain.categorization import CategorizationPlan
from app.domain.respondent import Respondent
from app.domain.task import TaskData


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(slots=True)
class QuestionRun:
    id: str
    question: str
    answers: list[Answer]
    analysis: AnalysisResult
    categorization_plan: CategorizationPlan | None = None
    created_at: datetime = field(default_factory=utc_now)
    provenance: dict[str, Any] = field(default_factory=dict)
    created_by: str | None = None
    author_name: str = ""


@dataclass(slots=True)
class Interview:
    id: str
    respondents: list[Respondent]
    task_dir: str | None = None
    questions: list[QuestionRun] = field(default_factory=list)
    status: Literal["active", "closed"] = "active"
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)
    title: str = "Новое исследование"
    objective: str = ""
    audience: str = ""
    seed: int | None = None
    task_snapshot: TaskData | None = None
    provenance: dict[str, Any] = field(default_factory=dict)
    company_id: str | None = None
    topic_id: str | None = None
    created_by: str | None = None
    topic_snapshot: dict[str, Any] = field(default_factory=dict)

    def add_question(self, question_run: QuestionRun) -> None:
        if self.status != "active":
            raise ValueError("Cannot add a question to a closed interview")
        self.questions.append(question_run)
        self.updated_at = utc_now()

    def close(self) -> None:
        self.status = "closed"
        self.updated_at = utc_now()
