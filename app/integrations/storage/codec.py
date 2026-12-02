from datetime import datetime
from pathlib import Path
from typing import Any, Literal, cast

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


def interview_to_dict(interview: Interview) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "id": interview.id,
        "respondents": [
            {
                "id": respondent.id,
                "profile": respondent.profile,
                "biography_id": respondent.biography_id,
            }
            for respondent in interview.respondents
        ],
        "task_dir": interview.task_dir,
        "company_id": interview.company_id,
        "topic_id": interview.topic_id,
        "created_by": interview.created_by,
        "topic_snapshot": interview.topic_snapshot,
        "title": interview.title,
        "objective": interview.objective,
        "audience": interview.audience,
        "seed": interview.seed,
        "provenance": interview.provenance,
        "task_snapshot": _task_to_dict(interview.task_snapshot),
        "questions": [
            {
                "id": question.id,
                "created_by": question.created_by,
                "author_name": question.author_name,
                "question": question.question,
                "answers": [
                    {
                        "respondent_id": answer.respondent_id,
                        "text": answer.text,
                        "source": answer.source,
                        "latency_ms": answer.latency_ms,
                        "model": answer.model,
                        "provider": answer.provider,
                        "context": answer.context,
                        "categories": [
                            {
                                "dimension_id": assignment.dimension_id,
                                "category_id": assignment.category_id,
                                "label": assignment.label,
                                "confidence": assignment.confidence,
                            }
                            for assignment in answer.categories
                        ],
                    }
                    for answer in question.answers
                ],
                "analysis": {
                    "summary": question.analysis.summary,
                    "chart": {
                        "type": question.analysis.chart.type,
                        "title": question.analysis.chart.title,
                        "points": [
                            {
                                "respondent_id": point.respondent_id,
                                "label": point.label,
                                "value": point.value,
                            }
                            for point in question.analysis.chart.points
                        ],
                        "unit": question.analysis.chart.unit,
                    },
                    "source": question.analysis.source,
                    "model": question.analysis.model,
                    "provider": question.analysis.provider,
                },
                "categorization_plan": _plan_to_dict(question.categorization_plan),
                "created_at": question.created_at.isoformat(),
                "provenance": question.provenance,
            }
            for question in interview.questions
        ],
        "status": interview.status,
        "created_at": interview.created_at.isoformat(),
        "updated_at": interview.updated_at.isoformat(),
    }


def interview_from_dict(payload: dict[str, Any]) -> Interview:
    schema_version = payload.get("schema_version")
    if schema_version != 1:
        raise ValueError(f"Unsupported interview schema version: {schema_version}")

    return Interview(
        id=str(payload["id"]),
        respondents=[
            Respondent(
                id=str(item["id"]),
                profile=dict(item["profile"]),
                biography_id=_optional_str(item.get("biography_id")),
            )
            for item in cast(list[dict[str, Any]], payload["respondents"])
        ],
        task_dir=_optional_str(payload.get("task_dir")),
        company_id=_optional_str(payload.get("company_id")),
        topic_id=_optional_str(payload.get("topic_id")),
        created_by=_optional_str(payload.get("created_by")),
        topic_snapshot=dict(payload.get("topic_snapshot", {})),
        title=str(payload.get("title", "Новое исследование")),
        objective=str(payload.get("objective", "")),
        audience=str(payload.get("audience", "")),
        seed=cast(int | None, payload.get("seed")),
        provenance=dict(payload.get("provenance", {})),
        task_snapshot=_task_from_dict(payload.get("task_snapshot")),
        questions=[
            _question_from_dict(item)
            for item in cast(list[dict[str, Any]], payload["questions"])
        ],
        status=cast(Literal["active", "closed"], payload["status"]),
        created_at=datetime.fromisoformat(str(payload["created_at"])),
        updated_at=datetime.fromisoformat(str(payload["updated_at"])),
    )


def _question_from_dict(payload: dict[str, Any]) -> QuestionRun:
    analysis = cast(dict[str, Any], payload["analysis"])
    chart = cast(dict[str, Any], analysis["chart"])
    return QuestionRun(
        id=str(payload["id"]),
        question=str(payload["question"]),
        created_by=_optional_str(payload.get("created_by")),
        author_name=str(payload.get("author_name", "")),
        answers=[
            _answer_from_dict(item)
            for item in cast(list[dict[str, Any]], payload["answers"])
        ],
        analysis=AnalysisResult(
            summary=str(analysis["summary"]),
            chart=ChartData(
                type=cast(Literal["categorical", "numeric"], chart["type"]),
                title=str(chart["title"]),
                points=[
                    ChartPoint(
                        respondent_id=str(point["respondent_id"]),
                        label=str(point["label"]),
                        value=float(point["value"]),
                    )
                    for point in cast(list[dict[str, Any]], chart["points"])
                ],
                unit=_optional_str(chart.get("unit")),
            ),
            source=str(analysis["source"]),
            model=_optional_str(analysis.get("model")),
            provider=_optional_str(analysis.get("provider")),
        ),
        categorization_plan=_plan_from_dict(payload.get("categorization_plan")),
        created_at=datetime.fromisoformat(str(payload["created_at"])),
        provenance=dict(payload.get("provenance", {})),
    )


def _answer_from_dict(payload: dict[str, Any]) -> Answer:
    return Answer(
        respondent_id=str(payload["respondent_id"]),
        text=str(payload["text"]),
        source=str(payload["source"]),
        latency_ms=int(payload["latency_ms"]),
        model=_optional_str(payload.get("model")),
        provider=_optional_str(payload.get("provider")),
        context=dict(cast(dict[str, Any], payload.get("context", {}))),
        categories=tuple(
            CategoryAssignment(
                dimension_id=str(item["dimension_id"]),
                category_id=str(item["category_id"]),
                label=str(item["label"]),
                confidence=(
                    float(item["confidence"])
                    if item.get("confidence") is not None
                    else None
                ),
            )
            for item in cast(list[dict[str, Any]], payload.get("categories", []))
        ),
    )


def _plan_to_dict(plan: CategorizationPlan | None) -> dict[str, Any] | None:
    if plan is None:
        return None
    return {
        "question_type": plan.question_type,
        "dimensions": [
            {
                "id": dimension.id,
                "label": dimension.label,
                "mode": dimension.mode,
                "categories": [
                    {
                        "id": category.id,
                        "label": category.label,
                        "description": category.description,
                    }
                    for category in dimension.categories
                ],
            }
            for dimension in plan.dimensions
        ],
    }


def _plan_from_dict(value: Any) -> CategorizationPlan | None:
    if value is None:
        return None
    payload = cast(dict[str, Any], value)
    return CategorizationPlan(
        question_type=str(payload["question_type"]),
        dimensions=tuple(
            CategoryDimension(
                id=str(dimension["id"]),
                label=str(dimension["label"]),
                mode=cast(Literal["single", "multi"], dimension["mode"]),
                categories=tuple(
                    CategoryOption(
                        id=str(category["id"]),
                        label=str(category["label"]),
                        description=str(category.get("description", "")),
                    )
                    for category in cast(list[dict[str, Any]], dimension["categories"])
                ),
            )
            for dimension in cast(list[dict[str, Any]], payload["dimensions"])
        ),
    )


def _optional_str(value: Any) -> str | None:
    return None if value is None else str(value)


def _task_to_dict(task: TaskData | None) -> dict[str, Any] | None:
    if task is None:
        return None
    return {
        "directory": str(task.directory) if task.directory is not None else None,
        "respondents_path": (
            str(task.respondents_path) if task.respondents_path is not None else None
        ),
        "skill_text": task.skill_text,
        "categorization_framework": task.categorization_framework,
        "profile_overlay": task.profile_overlay,
        "record_overlays": list(task.record_overlays),
        "biography_overlays": task.biography_overlays,
    }


def _task_from_dict(payload: dict[str, Any] | None) -> TaskData | None:
    if payload is None:
        return None
    return TaskData(
        directory=Path(payload["directory"]) if payload.get("directory") else None,
        respondents_path=(
            Path(payload["respondents_path"])
            if payload.get("respondents_path")
            else None
        ),
        skill_text=str(payload.get("skill_text", "")),
        categorization_framework=str(payload.get("categorization_framework", "")),
        profile_overlay=dict(payload.get("profile_overlay", {})),
        record_overlays=tuple(payload.get("record_overlays", [])),
        biography_overlays=dict(payload.get("biography_overlays", {})),
    )
