from app.application.answer_generator import clean_answer
from app.domain.answer import Answer
from app.domain.categorization import CategoryAssignment
from app.domain.respondent import Respondent
from app.rules.chart_repair import build_categorical_chart, category_label
from app.rules.context_selection import select_context
from app.rules.direct_answers import resolve_direct_answer


def test_direct_answer_precedes_llm_for_known_purchase_frequency() -> None:
    respondent = Respondent(
        "r1",
        {
            "category_behavior": {
                "household": {"purchase_frequency": "два раза в неделю"}
            }
        },
    )
    answer = resolve_direct_answer(
        respondent, "Как часто покупаете товары этой категории?"
    )
    assert answer is not None
    assert answer.text == "Покупаю такие товары два раза в неделю."


def test_usage_question_does_not_reuse_purchase_frequency() -> None:
    respondent = Respondent(
        "r1",
        {"category_behavior": {"household": {"purchase_frequency": "ежедневно"}}},
    )
    assert resolve_direct_answer(respondent, "Как часто пользуетесь товаром?") is None


def test_direct_fact_uses_the_category_from_the_question() -> None:
    respondent = Respondent(
        "r1",
        {
            "category_behavior": {
                "молочные продукты": {"purchase_frequency": "ежедневно"},
                "товары для дома": {"purchase_frequency": "раз в месяц"},
            }
        },
    )
    answer = resolve_direct_answer(respondent, "Как часто покупаете товары для дома?")
    assert answer is not None
    assert "раз в месяц" in answer.text
    assert answer.context["category"] == "товары для дома"
    assert (
        resolve_direct_answer(respondent, "Как часто покупаете товары этой категории?")
        is None
    )
    assert (
        resolve_direct_answer(
            respondent, "Как часто покупаете молочные продукты и товары для дома?"
        )
        is None
    )
    context = select_context(respondent.profile, "Как часто покупаете молочку?")
    assert set(context["category_behavior"]) == {"молочные продукты"}


def test_partial_categorization_does_not_drop_uncategorized_answers() -> None:
    answers = [
        Answer(
            "r1",
            "Цена",
            "llm",
            categories=(CategoryAssignment("criteria", "price", "Цена"),),
        ),
        Answer("r2", "Затрудняюсь ответить", "llm"),
    ]
    chart = build_categorical_chart(answers, "Ответы")
    assert sum(point.value for point in chart.points) == 2
    assert any(point.respondent_id == "r2" for point in chart.points)


def test_context_excludes_category_blocks_for_general_question() -> None:
    profile = {
        "social_demographics": {"age_group": "25-35"},
        "category_behavior": {"household": {"main_brand": "Brand"}},
        "custom": {"signal": "важно личное общение"},
    }
    context = select_context(profile, "Как вы относитесь к удалённой работе?")
    assert "category_behavior" not in context
    assert context["additional_profile"]["custom"]["signal"]


def test_chart_preserves_respondent_points_and_bounds_labels() -> None:
    answers = [
        Answer("r1", "Цена и знакомая марка важнее всего.", "llm"),
        Answer("r2", "Цена и знакомая марка важнее всего.", "llm"),
    ]
    chart = build_categorical_chart(answers, "Ответы")
    assert len(chart.points) == 2
    assert {point.respondent_id for point in chart.points} == {"r1", "r2"}
    assert all(point.value == 1 for point in chart.points)
    assert len(category_label(answers[0].text).split()) <= 5


def test_chart_counts_all_categories_assigned_to_each_answer() -> None:
    answers = [
        Answer(
            "r1",
            "Цена и вкус.",
            "llm",
            categories=(
                CategoryAssignment("criteria", "price", "Цена", 0.9),
                CategoryAssignment("criteria", "taste", "Вкус", 0.9),
            ),
        ),
        Answer(
            "r2",
            "Цена.",
            "llm",
            categories=(CategoryAssignment("criteria", "price", "Цена", 0.9),),
        ),
    ]

    chart = build_categorical_chart(answers, "Ответы")

    assert [(point.label, point.value) for point in chart.points] == [
        ("Цена", 2.0),
        ("Вкус", 1.0),
    ]


def test_clean_answer_removes_hidden_reasoning() -> None:
    text = "<think>Сравню поля.</think>\nFinal answer: Выбираю знакомую марку."
    assert clean_answer(text) == "Выбираю знакомую марку."
