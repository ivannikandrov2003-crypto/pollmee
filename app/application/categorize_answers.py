import json
import logging
import re
from dataclasses import replace
from typing import Any, TypeGuard

from app.core.errors import ExternalServiceError
from app.domain.answer import Answer
from app.domain.categorization import (
    CategorizationPlan,
    CategoryAssignment,
    CategoryDimension,
    CategoryOption,
)
from app.integrations.llm.base import ChatModel
from app.prompts.category_prompt import (
    build_answer_classification_messages,
    build_categorization_plan_messages,
    build_direct_categorization_messages,
)

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_THINK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_DIRECT_DIMENSION_ID = "response_categories"
_DIRECT_DIMENSION_LABEL = "Категории ответа"
logger = logging.getLogger(__name__)


def _valid_id(value: object) -> TypeGuard[str]:
    return (
        isinstance(value, str)
        and len(value) <= 64
        and value.replace("-", "_").isidentifier()
        and not value.startswith("_")
    )


def _json_object(content: str) -> dict[str, Any]:
    cleaned = _FENCE.sub("", _THINK.sub("", content).strip())
    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start < 0 or end <= start:
            raise
        payload = json.loads(cleaned[start : end + 1])
    if not isinstance(payload, dict):
        raise ValueError("LLM JSON response must be an object")
    return payload


def parse_categorization_plan(content: str) -> CategorizationPlan:
    payload = _json_object(content)
    raw_dimensions = payload.get("dimensions")
    if not isinstance(raw_dimensions, list):
        raise ValueError("Categorization plan must contain dimensions")

    dimensions: list[CategoryDimension] = []
    seen_dimensions: set[str] = set()
    for raw_dimension in raw_dimensions[:8]:
        if not isinstance(raw_dimension, dict):
            continue
        dimension_id = raw_dimension.get("id")
        label = raw_dimension.get("label")
        mode = raw_dimension.get("mode")
        if (
            not _valid_id(dimension_id)
            or dimension_id in seen_dimensions
            or not isinstance(label, str)
            or not label.strip()
            or mode not in {"single", "multi"}
        ):
            continue
        raw_categories = raw_dimension.get("categories")
        if not isinstance(raw_categories, list):
            continue
        categories: list[CategoryOption] = []
        seen_categories: set[str] = set()
        for raw_category in raw_categories[:40]:
            if not isinstance(raw_category, dict):
                continue
            category_id = raw_category.get("id")
            category_label = raw_category.get("label")
            description = raw_category.get("description", "")
            if (
                not _valid_id(category_id)
                or category_id in seen_categories
                or not isinstance(category_label, str)
                or not category_label.strip()
            ):
                continue
            seen_categories.add(category_id)
            categories.append(
                CategoryOption(
                    category_id,
                    category_label.strip()[:120],
                    description.strip()[:500] if isinstance(description, str) else "",
                )
            )
        if not categories:
            continue
        seen_dimensions.add(dimension_id)
        dimensions.append(
            CategoryDimension(
                dimension_id,
                label.strip()[:120],
                mode,
                tuple(categories),
            )
        )
    if not dimensions:
        raise ValueError("Categorization plan has no valid dimensions")
    question_type = payload.get("question_type", "unknown")
    if not isinstance(question_type, str) or not question_type.strip():
        question_type = "unknown"
    return CategorizationPlan(question_type.strip()[:120], tuple(dimensions))


def apply_classification(
    answers: list[Answer],
    plan: CategorizationPlan,
    content: str,
) -> list[Answer]:
    payload = _json_object(content)
    raw_answers = payload.get("answers")
    if not isinstance(raw_answers, list):
        raise ValueError("Classification must contain answers")

    dimensions = {dimension.id: dimension for dimension in plan.dimensions}
    dimensions_by_label = {
        dimension.label.casefold(): dimension for dimension in plan.dimensions
    }
    answer_ids = {answer.respondent_id for answer in answers}
    assignments_by_respondent: dict[str, list[CategoryAssignment]] = {}
    for raw_answer in raw_answers:
        if not isinstance(raw_answer, dict):
            continue
        respondent_id = raw_answer.get("respondent_id")
        if respondent_id not in answer_ids:
            continue
        raw_categories = raw_answer.get("categories")
        if not isinstance(raw_categories, list):
            continue
        assignments: list[CategoryAssignment] = []
        seen: set[tuple[str, str]] = set()
        for raw_assignment in raw_categories:
            if not isinstance(raw_assignment, dict):
                continue
            dimension_id = raw_assignment.get("dimension_id")
            if not isinstance(dimension_id, str):
                continue
            dimension = dimensions.get(dimension_id) or dimensions_by_label.get(
                dimension_id.casefold()
            )
            category_ids = raw_assignment.get("category_ids")
            if category_ids is None:
                category_ids = raw_assignment.get("category_id")
            if isinstance(category_ids, str):
                category_ids = [category_ids]
            if dimension is None or not isinstance(category_ids, list):
                continue
            confidence = raw_assignment.get("confidence")
            if not isinstance(confidence, (int, float)) or isinstance(confidence, bool):
                confidence = None
            elif not 0 <= confidence <= 1:
                confidence = None
            options = {category.id: category for category in dimension.categories}
            option_ids_by_label = {
                category.label.casefold(): category.id
                for category in dimension.categories
            }
            valid_ids: list[str] = []
            for category_id in category_ids:
                if not isinstance(category_id, str):
                    continue
                if category_id in options:
                    valid_ids.append(category_id)
                    continue
                matched_id = option_ids_by_label.get(category_id.casefold())
                if matched_id is not None:
                    valid_ids.append(matched_id)
            if dimension.mode == "single":
                if any(key[0] == dimension.id for key in seen):
                    continue
                valid_ids = valid_ids[:1]
            for category_id in valid_ids:
                key = (dimension.id, category_id)
                if key in seen:
                    continue
                seen.add(key)
                assignments.append(
                    CategoryAssignment(
                        dimension.id,
                        category_id,
                        options[category_id].label,
                        float(confidence) if confidence is not None else None,
                    )
                )
        assignments_by_respondent[respondent_id] = assignments

    return [
        replace(
            answer,
            categories=tuple(assignments_by_respondent.get(answer.respondent_id, [])),
        )
        for answer in answers
    ]


def parse_direct_categorization(
    answers: list[Answer],
    content: str,
) -> tuple[list[Answer], CategorizationPlan]:
    payload = _json_object(content)
    raw_categories = payload.get("categories")
    raw_answers = payload.get("answers")
    if not isinstance(raw_categories, list):
        raise ValueError("Direct categorization must contain categories")
    if not isinstance(raw_answers, list):
        raise ValueError("Direct categorization must contain answers")

    categories: list[CategoryOption] = []
    seen_categories: set[str] = set()
    for raw_category in raw_categories[:40]:
        if not isinstance(raw_category, dict):
            continue
        category_id = raw_category.get("id")
        label = raw_category.get("label")
        if (
            not _valid_id(category_id)
            or category_id in seen_categories
            or not isinstance(label, str)
            or not label.strip()
        ):
            continue
        seen_categories.add(category_id)
        categories.append(CategoryOption(category_id, label.strip()[:120]))
    if not categories:
        raise ValueError("Direct categorization has no valid categories")

    dimension = CategoryDimension(
        _DIRECT_DIMENSION_ID,
        _DIRECT_DIMENSION_LABEL,
        "multi",
        tuple(categories),
    )
    plan = CategorizationPlan("direct", (dimension,))
    answer_ids = {answer.respondent_id for answer in answers}
    options = {category.id: category for category in categories}
    assignments_by_respondent: dict[str, list[CategoryAssignment]] = {}

    for raw_answer in raw_answers:
        if not isinstance(raw_answer, dict):
            continue
        respondent_id = raw_answer.get("respondent_id")
        category_ids = raw_answer.get("category_ids")
        if respondent_id not in answer_ids or not isinstance(category_ids, list):
            continue
        confidence = raw_answer.get("confidence")
        if (
            not isinstance(confidence, (int, float))
            or isinstance(confidence, bool)
            or not 0 <= confidence <= 1
        ):
            confidence = None
        assignments: list[CategoryAssignment] = []
        seen_assignments: set[str] = set()
        for category_id in category_ids:
            if (
                not isinstance(category_id, str)
                or category_id in seen_assignments
                or category_id not in options
            ):
                continue
            seen_assignments.add(category_id)
            assignments.append(
                CategoryAssignment(
                    _DIRECT_DIMENSION_ID,
                    category_id,
                    options[category_id].label,
                    float(confidence) if confidence is not None else None,
                )
            )
        assignments_by_respondent[respondent_id] = assignments

    categorized = [
        replace(
            answer,
            categories=tuple(assignments_by_respondent.get(answer.respondent_id, [])),
        )
        for answer in answers
    ]
    return categorized, plan


class CategorizeAnswers:
    def __init__(self, model: ChatModel | None) -> None:
        self.model = model

    async def build_plan(
        self, question: str, framework: str
    ) -> CategorizationPlan | None:
        if self.model is None or not framework.strip():
            return None
        try:
            response = await self.model.generate(
                build_categorization_plan_messages(question, framework)
            )
            return parse_categorization_plan(response.content)
        except (
            ExternalServiceError,
            json.JSONDecodeError,
            TypeError,
            ValueError,
        ) as error:
            logger.warning("Could not build categorization plan: %s", error)
            return None

    async def execute(
        self,
        question: str,
        answers: list[Answer],
        plan: CategorizationPlan | None = None,
    ) -> tuple[list[Answer], CategorizationPlan | None]:
        if self.model is None or not answers:
            return answers, plan
        try:
            if plan is not None:
                response = await self.model.generate(
                    build_answer_classification_messages(question, answers, plan)
                )
                return apply_classification(answers, plan, response.content), plan
            response = await self.model.generate(
                build_direct_categorization_messages(question, answers)
            )
            return parse_direct_categorization(answers, response.content)
        except (
            ExternalServiceError,
            json.JSONDecodeError,
            TypeError,
            ValueError,
        ) as error:
            logger.warning("Could not classify interview answers: %s", error)
            return answers, plan
