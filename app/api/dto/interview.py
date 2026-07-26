from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.domain.analysis import AnalysisResult
from app.domain.answer import Answer
from app.domain.categorization import CategorizationPlan
from app.domain.interview import Interview, QuestionRun
from app.domain.respondent import Respondent


class StartInterviewRequest(BaseModel):
    respondent_count: int = Field(default=8, ge=1, le=1000)
    seed: int | None = None
    task_dir: str | None = Field(default=None, max_length=1000)


class AskQuestionRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


class RespondentDTO(BaseModel):
    id: str
    label: str
    gender: str
    age_group: str
    region: str
    profession: str
    buyer_type: str
    profile: dict[str, Any]


class AnswerDTO(BaseModel):
    respondent_id: str
    text: str
    source: str
    latency_ms: int
    model: str | None
    provider: str | None
    categories: list["CategoryAssignmentDTO"]


class CategoryOptionDTO(BaseModel):
    id: str
    label: str
    description: str


class CategoryDimensionDTO(BaseModel):
    id: str
    label: str
    mode: Literal["single", "multi"]
    categories: list[CategoryOptionDTO]


class CategorizationPlanDTO(BaseModel):
    question_type: str
    dimensions: list[CategoryDimensionDTO]


class CategoryAssignmentDTO(BaseModel):
    dimension_id: str
    category_id: str
    label: str
    confidence: float | None


class ChartPointDTO(BaseModel):
    respondent_id: str
    label: str
    value: float


class ChartDTO(BaseModel):
    type: Literal["categorical", "numeric"]
    title: str
    unit: str | None
    points: list[ChartPointDTO]


class AnalysisDTO(BaseModel):
    summary: str
    chart: ChartDTO
    source: str
    model: str | None
    provider: str | None


class QuestionRunDTO(BaseModel):
    id: str
    question: str
    answers: list[AnswerDTO]
    analysis: AnalysisDTO
    categorization_plan: CategorizationPlanDTO | None
    created_at: datetime


class InterviewDTO(BaseModel):
    id: str
    status: str
    respondent_count: int
    respondents: list[RespondentDTO]
    questions: list[QuestionRunDTO]
    created_at: datetime
    updated_at: datetime


def respondent_dto(item: Respondent, index: int) -> RespondentDTO:
    return RespondentDTO(
        id=item.id,
        label=f"Респондент {index:02d}",
        gender=item.value("social_demographics", "gender"),
        age_group=item.value("social_demographics", "age_group"),
        region=item.value("social_demographics", "residence_region"),
        profession=item.value("socioeconomics", "profession"),
        buyer_type=item.value("consumer_style", "buyer_type"),
        profile=item.profile,
    )


def answer_dto(item: Answer) -> AnswerDTO:
    return AnswerDTO(
        respondent_id=item.respondent_id,
        text=item.text,
        source=item.source,
        latency_ms=item.latency_ms,
        model=item.model,
        provider=item.provider,
        categories=[
            CategoryAssignmentDTO(
                dimension_id=assignment.dimension_id,
                category_id=assignment.category_id,
                label=assignment.label,
                confidence=assignment.confidence,
            )
            for assignment in item.categories
        ],
    )


def categorization_plan_dto(
    item: CategorizationPlan | None,
) -> CategorizationPlanDTO | None:
    if item is None:
        return None
    return CategorizationPlanDTO(
        question_type=item.question_type,
        dimensions=[
            CategoryDimensionDTO(
                id=dimension.id,
                label=dimension.label,
                mode=dimension.mode,
                categories=[
                    CategoryOptionDTO(
                        id=category.id,
                        label=category.label,
                        description=category.description,
                    )
                    for category in dimension.categories
                ],
            )
            for dimension in item.dimensions
        ],
    )


def analysis_dto(item: AnalysisResult) -> AnalysisDTO:
    return AnalysisDTO(
        summary=item.summary,
        chart=ChartDTO(
            type=item.chart.type,
            title=item.chart.title,
            unit=item.chart.unit,
            points=[
                ChartPointDTO(
                    respondent_id=point.respondent_id,
                    label=point.label,
                    value=point.value,
                )
                for point in item.chart.points
            ],
        ),
        source=item.source,
        model=item.model,
        provider=item.provider,
    )


def question_dto(item: QuestionRun) -> QuestionRunDTO:
    return QuestionRunDTO(
        id=item.id,
        question=item.question,
        answers=[answer_dto(answer) for answer in item.answers],
        analysis=analysis_dto(item.analysis),
        categorization_plan=categorization_plan_dto(item.categorization_plan),
        created_at=item.created_at,
    )


def interview_dto(item: Interview) -> InterviewDTO:
    return InterviewDTO(
        id=item.id,
        status=item.status,
        respondent_count=len(item.respondents),
        respondents=[
            respondent_dto(respondent, index)
            for index, respondent in enumerate(item.respondents, start=1)
        ],
        questions=[question_dto(question) for question in item.questions],
        created_at=item.created_at,
        updated_at=item.updated_at,
    )
