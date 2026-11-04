"""Build reproducible analytics from answers and respondent profiles."""

from collections import Counter, defaultdict
from dataclasses import dataclass

from app.domain.answer import Answer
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
class SegmentComparison:
    field: str
    baseline: str
    segments: tuple[tuple[str, int, tuple[tuple[str, float], ...]], ...]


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
) -> AnalyticsResult:
    """Calculate counts from raw assignments; percentages are a presentation concern.

    A multi-select category can legitimately appear in more than one chart row,
    while the selected respondent count remains the denominator shown to users.
    """
    requested_filters = filters or {}
    valid_filters = {
        field: tuple(value for value in values if value)
        for field, values in requested_filters.items()
        if field in ANALYTIC_FIELDS and values
    }
    respondent_by_id = {respondent.id: respondent for respondent in respondents}
    selected_ids = {
        respondent.id
        for respondent in respondents
        if _matches_filters(respondent, valid_filters)
    }
    selected_answers = [
        answer
        for answer in answers
        if answer.respondent_id in selected_ids
        and answer.respondent_id in respondent_by_id
    ]
    points = _points(selected_answers)
    cross_table = _cross_table(
        selected_answers, respondent_by_id, cross_tab_field, selected_ids
    )
    comparison = _comparison(
        selected_answers, respondent_by_id, compare_field, selected_ids
    )
    return AnalyticsResult(
        total_respondents=len(respondents),
        selected_respondents=len(selected_ids),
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


def _points(answers: list[Answer]) -> tuple[AnalyticPoint, ...]:
    grouped: dict[str, list[str]] = defaultdict(list)
    for answer in answers:
        labels = [assignment.label for assignment in answer.categories] or [
            category_label(answer.text)
        ]
        for label in dict.fromkeys(labels):
            grouped[label].append(answer.respondent_id)
    return tuple(
        AnalyticPoint(label, len(ids), tuple(ids))
        for label, ids in sorted(
            grouped.items(), key=lambda item: (-len(item[1]), item[0])
        )
    )


def _cross_table(
    answers: list[Answer],
    respondents: dict[str, Respondent],
    field: str | None,
    selected_ids: set[str],
) -> CrossTable | None:
    if field not in ANALYTIC_FIELDS:
        return None
    columns = tuple(
        sorted(
            {
                _field_value(respondents[respondent_id], field)
                for respondent_id in selected_ids
            }
        )
    )
    if not columns:
        return CrossTable(field, (), (), ())
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for answer in answers:
        column = _field_value(respondents[answer.respondent_id], field)
        labels = [assignment.label for assignment in answer.categories] or [
            category_label(answer.text)
        ]
        for label in dict.fromkeys(labels):
            counts[label][column] += 1
    rows = tuple(
        (label, tuple(by_column[column] for column in columns))
        for label, by_column in sorted(
            counts.items(), key=lambda item: (-sum(item[1].values()), item[0])
        )
    )
    column_totals = tuple(
        sum(
            _field_value(respondents[respondent_id], field) == column
            for respondent_id in selected_ids
        )
        for column in columns
    )
    return CrossTable(field, columns, rows, column_totals)


def _comparison(
    answers: list[Answer],
    respondents: dict[str, Respondent],
    field: str | None,
    selected_ids: set[str],
) -> SegmentComparison | None:
    if field not in ANALYTIC_FIELDS or not selected_ids:
        return None
    all_labels = {point.label for point in _points(answers)}
    by_segment: dict[str, list[Answer]] = defaultdict(list)
    for answer in answers:
        by_segment[_field_value(respondents[answer.respondent_id], field)].append(
            answer
        )
    baseline_counts = {point.label: point.count for point in _points(answers)}
    baseline_n = len(selected_ids)
    baseline = "Вся выбранная аудитория"
    segments = []
    for segment, segment_answers in sorted(by_segment.items()):
        segment_ids = {
            answer.respondent_id
            for answer in segment_answers
            if answer.respondent_id in selected_ids
        }
        segment_counts = {
            point.label: point.count for point in _points(segment_answers)
        }
        deltas = tuple(
            (
                label,
                round(
                    100 * segment_counts.get(label, 0) / len(segment_ids)
                    - 100 * baseline_counts.get(label, 0) / baseline_n,
                    1,
                ),
            )
            for label in sorted(all_labels)
        )
        segments.append((segment, len(segment_ids), deltas))
    return SegmentComparison(field, baseline, tuple(segments))


def _matches_filters(
    respondent: Respondent, filters: dict[str, tuple[str, ...]]
) -> bool:
    return all(
        _field_value(respondent, field) in values for field, values in filters.items()
    )


def _field_value(respondent: Respondent, field: str) -> str:
    return respondent.value(*ANALYTIC_FIELDS[field])

