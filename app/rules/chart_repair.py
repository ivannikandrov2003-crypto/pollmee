import re

from app.domain.analysis import ChartData, ChartPoint
from app.domain.answer import Answer

_SPACE = re.compile(r"\s+")
_PUNCTUATION = re.compile(r"[^\w\s-]", re.UNICODE)


def category_label(text: str, *, max_words: int = 5) -> str:
    cleaned = _SPACE.sub(" ", _PUNCTUATION.sub(" ", text.lower())).strip()
    words = cleaned.split()[:max_words]
    return " ".join(words).capitalize() if words else "Без ответа"


def build_categorical_chart(answers: list[Answer], title: str) -> ChartData:
    categorized = [answer for answer in answers if answer.categories]
    if categorized:
        counts: dict[tuple[str, str], int] = {}
        labels: dict[tuple[str, str], str] = {}
        for answer in categorized:
            for assignment in answer.categories:
                key = (assignment.dimension_id, assignment.category_id)
                counts[key] = counts.get(key, 0) + 1
                labels[key] = assignment.label
        points = [
            ChartPoint(
                f"{dimension_id}:{category_id}",
                labels[(dimension_id, category_id)],
                float(count),
            )
            for (dimension_id, category_id), count in counts.items()
        ]
        points.extend(
            ChartPoint(answer.respondent_id, category_label(answer.text), 1.0)
            for answer in answers
            if not answer.categories
        )
        return ChartData(type="categorical", title=title[:200], points=points)

    fallback_labels = [category_label(answer.text) for answer in answers]
    points = [
        ChartPoint(answer.respondent_id, label, 1.0)
        for answer, label in zip(answers, fallback_labels, strict=True)
    ]
    return ChartData(type="categorical", title=title[:200], points=points)
