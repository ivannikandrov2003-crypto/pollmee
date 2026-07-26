from dataclasses import dataclass, field
from typing import Literal


@dataclass(slots=True, frozen=True)
class ChartPoint:
    respondent_id: str
    label: str
    value: float = 1.0


@dataclass(slots=True, frozen=True)
class ChartData:
    type: Literal["categorical", "numeric"]
    title: str
    points: list[ChartPoint] = field(default_factory=list)
    unit: str | None = None


@dataclass(slots=True, frozen=True)
class AnalysisResult:
    summary: str
    chart: ChartData
    source: str = "rules"
    model: str | None = None
    provider: str | None = None
