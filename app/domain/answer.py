from dataclasses import dataclass, field
from typing import Any

from app.domain.categorization import CategoryAssignment


@dataclass(slots=True, frozen=True)
class Answer:
    respondent_id: str
    text: str
    source: str
    latency_ms: int = 0
    model: str | None = None
    provider: str | None = None
    context: dict[str, Any] = field(default_factory=dict)
    categories: tuple[CategoryAssignment, ...] = ()
