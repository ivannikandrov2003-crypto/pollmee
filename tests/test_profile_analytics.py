from app.application.profile_analytics import build_analytics
from app.domain.answer import Answer
from app.domain.categorization import CategoryAssignment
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
    assert result.comparison.segments[0][1] == 1

