from dataclasses import dataclass
from typing import Literal


@dataclass(slots=True, frozen=True)
class CategoryOption:
    id: str
    label: str
    description: str = ""


@dataclass(slots=True, frozen=True)
class CategoryDimension:
    id: str
    label: str
    mode: Literal["single", "multi"]
    categories: tuple[CategoryOption, ...] = ()


@dataclass(slots=True, frozen=True)
class CategorizationPlan:
    question_type: str
    dimensions: tuple[CategoryDimension, ...] = ()


@dataclass(slots=True, frozen=True)
class CategoryAssignment:
    dimension_id: str
    category_id: str
    label: str
    confidence: float | None = None
