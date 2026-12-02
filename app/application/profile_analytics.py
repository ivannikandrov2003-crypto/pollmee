"""Build reproducible analytics from answers and respondent profiles."""

from collections import Counter, defaultdict
from dataclasses import dataclass

from app.domain.answer import Answer
from app.domain.categorization import CategorizationPlan
from app.domain.respondent import Respondent
from app.rules.chart_repair import category_label

ANALYTIC_FIELDS: dict[str, tuple[str, ...]] = {
    "city": ("social_demographics", "residence_region"),
    "age_group": ("social_demographics", "age_group"),
    "settlement_type": ("social_demographics", "settlement_type"),
    "employment": ("socioeconomics", "employment"),
    "work_format": ("socioeconomics", "work_format"),
    "work_schedule": ("socioeconomics", "work_schedule"),
    "profession": ("socioeconomics", "profession"),
    "buyer_type": ("consumer_style", "buyer_type"),
    "price_sensitivity": ("psychographics", "price_sensitivity"),
    "purchase_format": ("retail_profile", "main_purchase_format"),
}


CategoryKey = tuple[str | None, str]


@dataclass(slots=True, frozen=True)
class AnalyticPoint:
    label: str
    count: int
    respondent_ids: tuple[str, ...]


@dataclass(slots=True, frozen=True)
class CrossTable:
    field: str
    columns: tuple[str, ...]
    rows: tuple[tuple[str, tuple[int, ...]], ...]
    column_totals: tuple[int, ...]


@dataclass(slots=True, frozen=True)
class SegmentCategory:
    label: str
    share_pct: float
    baseline_pct: float
    delta_pp: float


@dataclass(slots=True, frozen=True)
class Segment:
    label: str
    respondent_count: int
    categories: tuple[SegmentCategory, ...]


@dataclass(slots=True, frozen=True)
class SegmentComparison:
    field: str
    baseline: str
    segments: tuple[Segment, ...]


@dataclass(slots=True, frozen=True)
class AnalyticsResult:
    total_respondents: int
    selected_respondents: int
    points: tuple[AnalyticPoint, ...]
    filters: dict[str, tuple[str, ...]]
    cross_table: CrossTable | None
    comparison: SegmentComparison | None


def build_analytics(
    respondents: list[Respondent],
    answers: list[Answer],
    *,
    filters: dict[str, list[str]] | None = None,
    cross_tab_field: str | None = None,
    compare_field: str | None = None,
    categorization_plan: CategorizationPlan | None = None,
) -> AnalyticsResult:
    """Count unique respondents per category against the selected audience."""
    requested_filters = filters or {}
    valid_filters = {
        field: tuple(value for value in values if value)
        for field, values in requested_filters.items()
        if field in ANALYTIC_FIELDS and values
    }
    selected = {
        respondent.id: respondent
        for respondent in respondents
        if _matches_filters(respondent, valid_filters)
    }
    known_ids = {respondent.id for respondent in respondents}
    points = _points(answers, known_ids, set(selected), categorization_plan)
    cross_table = _cross_table(points, selected, cross_tab_field)
    comparison_table = (
        cross_table
        if compare_field == cross_tab_field
        else _cross_table(points, selected, compare_field)
    )
    comparison = (
        _comparison(comparison_table, len(selected))
        if comparison_table is not None and selected
        else None
    )
    return AnalyticsResult(
        total_respondents=len(respondents),
        selected_respondents=len(selected),
        points=points,
        filters=valid_filters,
        cross_table=cross_table,
        comparison=comparison,
    )


def filter_options(respondents: list[Respondent]) -> dict[str, tuple[str, ...]]:
    return {
        field: tuple(
            sorted(
                {
                    _field_value(respondent, field)
                    for respondent in respondents
                    if _field_value(respondent, field) != "не указано"
                }
            )
        )
        for field in ANALYTIC_FIELDS
    }


def _points(
    answers: list[Answer],
    known_ids: set[str],
    selected_ids: set[str],
    plan: CategorizationPlan | None,
) -> tuple[AnalyticPoint, ...]:
    labels: dict[CategoryKey, str] = {}
    grouped: dict[CategoryKey, dict[str, None]] = defaultdict(dict)
    for answer in answers:
        if answer.respondent_id not in known_ids:
            continue
        assignments: list[tuple[CategoryKey, str]] = [
            ((category.dimension_id, category.category_id), category.label)
            for category in answer.categories
        ]
        if not assignments:
            label = category_label(answer.text)
            assignments = [((None, label), label)]
        for key, label in assignments:
            labels.setdefault(key, label)
            if answer.respondent_id in selected_ids:
                grouped[key][answer.respondent_id] = None

    display_labels = _display_labels(labels, plan)
    return tuple(
        AnalyticPoint(display_labels[key], len(ids), tuple(ids))
        for key, ids in sorted(
            grouped.items(), key=lambda item: (-len(item[1]), display_labels[item[0]])
        )
    )


def _display_labels(
    labels: dict[CategoryKey, str], plan: CategorizationPlan | None
) -> dict[CategoryKey, str]:
    dimensions = (
        {dimension.id: dimension.label for dimension in plan.dimensions} if plan else {}
    )
    label_counts = Counter(labels.values())
    used = set(labels.values())
    display_labels = {}
    for key, label in labels.items():
        if label_counts[label] == 1:
            display_labels[key] = label
            continue
        dimension_id, _ = key
        dimension_label = (
            dimensions.get(dimension_id, dimension_id)
            if dimension_id is not None
            else "Без категории"
        )
        base = f"{label} · {dimension_label}"
        display_label = base
        suffix = 2
        while display_label in used:
            display_label = f"{base} ({suffix})"
            suffix += 1
        used.add(display_label)
        display_labels[key] = display_label
    return display_labels


def _cross_table(
    points: tuple[AnalyticPoint, ...],
    respondents: dict[str, Respondent],
    field: str | None,
) -> CrossTable | None:
    if field not in ANALYTIC_FIELDS:
        return None
    by_id = {
        respondent_id: _field_value(respondent, field)
        for respondent_id, respondent in respondents.items()
    }
    totals = Counter(by_id.values())
    columns = tuple(sorted(totals))
    rows = []
    for point in points:
        counts = Counter(by_id[respondent_id] for respondent_id in point.respondent_ids)
        rows.append((point.label, tuple(counts[column] for column in columns)))
    return CrossTable(field, columns, tuple(rows), tuple(totals[c] for c in columns))


def _comparison(table: CrossTable, baseline_n: int) -> SegmentComparison:
    baseline_shares = [
        (label, counts, 100 * sum(counts) / baseline_n) for label, counts in table.rows
    ]
    segments = []
    for index, (column, size) in enumerate(
        zip(table.columns, table.column_totals, strict=True)
    ):
        categories = []
        for label, counts, baseline_share in baseline_shares:
            share = 100 * counts[index] / size
            categories.append(
                SegmentCategory(
                    label=label,
                    share_pct=round(share, 1),
                    baseline_pct=round(baseline_share, 1),
                    delta_pp=round(share - baseline_share, 1),
                )
            )
        segments.append(Segment(column, size, tuple(categories)))
    return SegmentComparison(table.field, "Вся выбранная аудитория", tuple(segments))


def _matches_filters(
    respondent: Respondent, filters: dict[str, tuple[str, ...]]
) -> bool:
    return all(
        _field_value(respondent, field) in values for field, values in filters.items()
    )


def _field_value(respondent: Respondent, field: str) -> str:
    return respondent.value(*ANALYTIC_FIELDS[field])
