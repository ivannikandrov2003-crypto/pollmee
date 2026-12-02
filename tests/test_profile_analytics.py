from app.application.profile_analytics import build_analytics
from app.domain.answer import Answer
from app.domain.categorization import (
    CategorizationPlan,
    CategoryAssignment,
    CategoryDimension,
)
from app.domain.respondent import Respondent


def _respondent(respondent_id: str, city: str, work_format: str) -> Respondent:
    return Respondent(
        respondent_id,
        {
            "social_demographics": {"residence_region": city, "age_group": "25–34"},
            "socioeconomics": {"work_format": work_format},
            "consumer_style": {"buyer_type": "прагматик"},
            "psychographics": {"price_sensitivity": "средняя"},
            "retail_profile": {"main_purchase_format": "магазин у дома"},
        },
    )


def test_analytics_filters_raw_answers_and_preserves_respondent_links() -> None:
    respondents = [
        _respondent("r1", "Казань", "удалённо"),
        _respondent("r2", "Москва", "офис"),
        _respondent("r3", "Казань", "офис"),
    ]
    answers = [
        Answer(
            "r1",
            "Цена важна",
            "rules",
            categories=(CategoryAssignment("criteria", "price", "Цена", 1.0),),
        ),
        Answer(
            "r2",
            "Вкус важен",
            "rules",
            categories=(CategoryAssignment("criteria", "taste", "Вкус", 1.0),),
        ),
        Answer(
            "r3",
            "Цена важна",
            "rules",
            categories=(CategoryAssignment("criteria", "price", "Цена", 1.0),),
        ),
    ]

    result = build_analytics(
        respondents,
        answers,
        filters={"city": ["Казань"]},
        cross_tab_field="work_format",
        compare_field="work_format",
    )

    assert result.total_respondents == 3
    assert result.selected_respondents == 2
    assert [
        (point.label, point.count, point.respondent_ids) for point in result.points
    ] == [("Цена", 2, ("r1", "r3"))]
    assert result.cross_table is not None
    assert result.cross_table.columns == ("офис", "удалённо")
    assert result.cross_table.rows == (("Цена", (1, 1)),)
    assert result.comparison is not None
    assert result.comparison.segments[0].respondent_count == 1


def test_segments_use_the_same_audience_as_the_cross_table() -> None:
    respondents = [
        _respondent("r1", "Казань", "офис"),
        _respondent("r2", "Казань", "офис"),
        _respondent("r3", "Казань", "удалённо"),
        _respondent("r4", "Казань", "удалённо"),
    ]
    answer = Answer(
        "r1",
        "Цена важна",
        "rules",
        categories=(CategoryAssignment("criteria", "price", "Цена"),),
    )

    result = build_analytics(
        respondents,
        [answer, answer],
        cross_tab_field="work_format",
        compare_field="work_format",
    )

    assert result.cross_table is not None
    assert result.cross_table.column_totals == (2, 2)
    assert result.cross_table.rows == (("Цена", (1, 0)),)
    assert result.points[0].respondent_ids == ("r1",)
    assert result.comparison is not None
    office, remote = result.comparison.segments
    assert (office.label, office.respondent_count) == ("офис", 2)
    assert (remote.label, remote.respondent_count) == ("удалённо", 2)
    (office_price,) = office.categories
    (remote_price,) = remote.categories
    assert (
        office_price.share_pct,
        office_price.baseline_pct,
        office_price.delta_pp,
    ) == (50, 25, 25)
    assert (
        remote_price.share_pct,
        remote_price.baseline_pct,
        remote_price.delta_pp,
    ) == (0, 25, -25)


def test_same_label_in_separate_dimensions_retains_its_meaning_after_filtering() -> (
    None
):
    respondents = [
        _respondent("r1", "Казань", "офис"),
        _respondent("r2", "Москва", "удалённо"),
    ]
    reasons = CategoryAssignment("reasons", "price", "Цена")
    barriers = CategoryAssignment("barriers", "price", "Цена")
    answers = [
        Answer("r1", "Цена как причина", "rules", categories=(reasons,)),
        Answer("r2", "Цена как барьер", "rules", categories=(barriers,)),
    ]
    plan = CategorizationPlan(
        "criteria",
        (
            CategoryDimension("reasons", "Причины", "single"),
            CategoryDimension("barriers", "Барьеры", "single"),
        ),
    )
    result = build_analytics(
        respondents,
        answers,
        cross_tab_field="work_format",
        compare_field="city",
        categorization_plan=plan,
    )

    assert result.cross_table is not None
    assert dict(result.cross_table.rows) == {
        "Цена · Барьеры": (0, 1),
        "Цена · Причины": (1, 0),
    }
    assert result.comparison is not None
    kazan = result.comparison.segments[0]
    assert kazan.label == "Казань"
    assert {category.label: category.delta_pp for category in kazan.categories} == {
        "Цена · Барьеры": -50,
        "Цена · Причины": 50,
    }

    filtered = build_analytics(
        respondents,
        answers,
        filters={"city": ["Казань"]},
        compare_field="city",
        categorization_plan=plan,
    )

    assert [point.label for point in filtered.points] == ["Цена · Причины"]
    assert filtered.comparison is not None
    assert filtered.comparison.segments[0].categories[0].delta_pp == 0
