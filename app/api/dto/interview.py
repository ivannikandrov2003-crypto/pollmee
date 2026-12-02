from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.application.profile_analytics import AnalyticsResult
from app.domain.analysis import AnalysisResult
from app.domain.answer import Answer
from app.domain.categorization import CategorizationPlan
from app.domain.interview import Interview, QuestionRun
from app.domain.respondent import Respondent
from app.rules.causal_validation import validate_profile


class StartInterviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    respondent_count: int = Field(default=8, ge=1, le=1000)
    seed: int | None = Field(default=None, ge=-(2**53 - 1), le=2**53 - 1)
    task_dir: str | None = Field(default=None, max_length=1000)
    title: str = Field(default="Новое исследование", max_length=200)
    objective: str = Field(default="", max_length=4000)
    audience: str = Field(default="", max_length=2000)


class AskQuestionRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


class AnalyticsRequest(BaseModel):
    filters: dict[str, list[str]] = Field(default_factory=dict)
    cross_tab_field: str | None = None
    compare_field: str | None = None


class RespondentDTO(BaseModel):
    id: str
    label: str
    gender: str
    age_group: str
    region: str
    profession: str
    buyer_type: str
    profile: dict[str, Any]
    quality_warnings: list[str] = Field(default_factory=list)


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


class AnalyticPointDTO(BaseModel):
    label: str
    count: int
    respondent_ids: list[str]


class CrossTableDTO(BaseModel):
    field: str
    columns: list[str]
    rows: list["CrossTableRowDTO"]
    column_totals: list[int]


class CrossTableRowDTO(BaseModel):
    label: str
    counts: list[int]


class SegmentCategoryDTO(BaseModel):
    label: str
    share_pct: float
    baseline_pct: float
    delta_pp: float


class SegmentDTO(BaseModel):
    label: str
    respondent_count: int
    deltas_pp: dict[str, float]
    categories: list[SegmentCategoryDTO]


class SegmentComparisonDTO(BaseModel):
    field: str
    baseline: str
    segments: list[SegmentDTO]


class AnalyticsDTO(BaseModel):
    total_respondents: int
    selected_respondents: int
    points: list[AnalyticPointDTO]
    filters: dict[str, list[str]]
    filter_options: dict[str, list[str]]
    cross_table: CrossTableDTO | None
    comparison: SegmentComparisonDTO | None


class ProfileQualityDTO(BaseModel):
    status: str
    respondent_count: int
    missing_fields: dict[str, int]
    causal_conflicts: dict[str, int]
    distributions: dict[str, dict[str, int]]


class QuestionRunDTO(BaseModel):
    id: str
    question: str
    answers: list[AnswerDTO]
    analysis: AnalysisDTO
    categorization_plan: CategorizationPlanDTO | None
    created_at: datetime
    provenance: dict[str, Any]
    created_by: str | None
    author_name: str


class InterviewDTO(BaseModel):
    id: str
    status: str
    respondent_count: int
    respondents: list[RespondentDTO]
    questions: list[QuestionRunDTO]
    created_at: datetime
    updated_at: datetime
    title: str
    objective: str
    audience: str
    seed: int | None
    provenance: dict[str, Any]
    company_id: str | None
    topic_id: str | None
    topic_title: str
    created_by: str | None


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
        quality_warnings=(
            [warning.message for warning in validate_profile(item.profile)]
            if item.biography_id is None
            else []
        ),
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


def analytics_dto(
    item: AnalyticsResult, filter_options: dict[str, tuple[str, ...]]
) -> AnalyticsDTO:
    cross_table = None
    if item.cross_table is not None:
        cross_table = CrossTableDTO(
            field=item.cross_table.field,
            columns=list(item.cross_table.columns),
            rows=[
                CrossTableRowDTO(label=label, counts=list(counts))
                for label, counts in item.cross_table.rows
            ],
            column_totals=list(item.cross_table.column_totals),
        )
    comparison = None
    if item.comparison is not None:
        comparison = SegmentComparisonDTO(
            field=item.comparison.field,
            baseline=item.comparison.baseline,
            segments=[
                SegmentDTO(
                    label=segment.label,
                    respondent_count=segment.respondent_count,
                    deltas_pp={
                        category.label: category.delta_pp
                        for category in segment.categories
                    },
                    categories=[
                        SegmentCategoryDTO(
                            label=category.label,
                            share_pct=category.share_pct,
                            baseline_pct=category.baseline_pct,
                            delta_pp=category.delta_pp,
                        )
                        for category in segment.categories
                    ],
                )
                for segment in item.comparison.segments
            ],
        )
    return AnalyticsDTO(
        total_respondents=item.total_respondents,
        selected_respondents=item.selected_respondents,
        points=[
            AnalyticPointDTO(
                label=point.label,
                count=point.count,
                respondent_ids=list(point.respondent_ids),
            )
            for point in item.points
        ],
        filters={field: list(values) for field, values in item.filters.items()},
        filter_options={
            field: list(values) for field, values in filter_options.items()
        },
        cross_table=cross_table,
        comparison=comparison,
    )


def question_dto(item: QuestionRun) -> QuestionRunDTO:
    return QuestionRunDTO(
        id=item.id,
        question=item.question,
        answers=[answer_dto(answer) for answer in item.answers],
        analysis=analysis_dto(item.analysis),
        categorization_plan=categorization_plan_dto(item.categorization_plan),
        created_at=item.created_at,
        provenance=item.provenance,
        created_by=item.created_by,
        author_name=item.author_name,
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
        title=item.title,
        objective=item.objective,
        audience=item.audience,
        seed=item.seed,
        provenance=item.provenance,
        company_id=item.company_id,
        topic_id=item.topic_id,
        topic_title=str(item.topic_snapshot.get("title", "")),
        created_by=item.created_by,
    )
