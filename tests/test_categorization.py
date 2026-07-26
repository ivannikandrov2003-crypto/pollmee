import asyncio

from app.application.categorize_answers import (
    CategorizeAnswers,
    apply_classification,
    parse_categorization_plan,
    parse_direct_categorization,
)
from app.domain.answer import Answer
from app.integrations.llm.base import Message, ModelResponse
from app.rules.chart_repair import build_categorical_chart


class DirectCategorizationModel:
    def __init__(self) -> None:
        self.requests: list[list[Message]] = []

    async def generate(self, messages: list[Message]) -> ModelResponse:
        self.requests.append(messages)
        return ModelResponse(
            """{
              "categories": [{"id": "price", "label": "Цена"}],
              "answers": [{
                "respondent_id": "R-001",
                "category_ids": ["price"],
                "confidence": 0.9
              }]
            }""",
            "gpt-oss:20b",
            "ollama",
        )


def test_plan_and_classification_are_validated_before_use() -> None:
    plan = parse_categorization_plan(
        """```json
        {
          "question_type": "factual",
          "dimensions": [{
            "id": "frequency",
            "label": "Частота",
            "mode": "single",
            "categories": [
              {"id": "rare", "label": "Rare buyer", "description": "Редко"},
              {"id": "regular", "label": "Regular buyer", "description": "Регулярно"}
            ]
          }]
        }
        ```"""
    )
    answers = [Answer("r1", "Покупаю примерно два раза в неделю.", "llm")]
    categorized = apply_classification(
        answers,
        plan,
        """{
          "answers": [{
            "respondent_id": "r1",
            "categories": [{
              "dimension_id": "frequency",
              "category_ids": ["regular", "invented"],
              "confidence": 0.92
            }]
          }]
        }""",
    )

    assert len(categorized[0].categories) == 1
    assert categorized[0].categories[0].category_id == "regular"
    assert categorized[0].categories[0].confidence == 0.92
    assert answers[0].categories == ()

    chart = build_categorical_chart(categorized, "Ответы")
    assert chart.points[0].label == "Regular buyer"


def test_plan_accepts_russian_ids_and_hidden_reasoning() -> None:
    plan = parse_categorization_plan(
        """<think>Найду подходящий раздел.</think>
        ```json
        {
          "question_type": "канал покупки",
          "dimensions": [{
            "id": "канал_покупки",
            "label": "Канал покупки",
            "mode": "single",
            "categories": [{
              "id": "супермаркет",
              "label": "Привычный покупатель в супермаркете"
            }]
          }]
        }
        ```"""
    )

    assert plan.dimensions[0].id == "канал_покупки"
    assert plan.dimensions[0].categories[0].id == "супермаркет"

    categorized = apply_classification(
        [Answer("r1", "Покупаю в ближайшем супермаркете.", "llm")],
        plan,
        """{
          "answers": [{
            "respondent_id": "r1",
            "categories": [{
              "dimension_id": "Канал покупки",
              "category_id": "Привычный покупатель в супермаркете",
              "confidence": 0.9
            }]
          }]
        }""",
    )

    assert categorized[0].categories[0].category_id == "супермаркет"


def test_direct_categorization_uses_every_assigned_category() -> None:
    answers = [
        Answer("R-001", "Важны цена, скидки и вкус.", "llm"),
        Answer("R-002", "Важны цена и состав.", "llm"),
    ]
    categorized, plan = parse_direct_categorization(
        answers,
        """{
          "categories": [
            {"id": "price", "label": "Цена"},
            {"id": "promo", "label": "Акции и скидки"},
            {"id": "taste", "label": "Вкус"},
            {"id": "composition", "label": "Состав"}
          ],
          "answers": [
            {
              "respondent_id": "R-001",
              "category_ids": ["price", "promo", "taste"],
              "confidence": 0.9
            },
            {
              "respondent_id": "R-002",
              "category_ids": ["price", "composition"],
              "confidence": 0.8
            }
          ]
        }""",
    )

    assert plan.dimensions[0].mode == "multi"
    assert [item.category_id for item in categorized[0].categories] == [
        "price",
        "promo",
        "taste",
    ]
    assert [item.category_id for item in categorized[1].categories] == [
        "price",
        "composition",
    ]

    chart = build_categorical_chart(categorized, "Ответы")
    points = {point.label: point.value for point in chart.points}
    assert points == {
        "Цена": 2.0,
        "Акции и скидки": 1.0,
        "Вкус": 1.0,
        "Состав": 1.0,
    }


def test_categorizer_sends_one_direct_postman_style_request() -> None:
    model = DirectCategorizationModel()
    answers = [Answer("R-001", "Для меня важна цена.", "llm")]

    categorized, plan = asyncio.run(
        CategorizeAnswers(model).execute("Что важно при выборе?", answers)
    )

    assert len(model.requests) == 1
    assert model.requests[0][0]["role"] == "system"
    assert '"categories"' in model.requests[0][0]["content"]
    assert '"category_ids"' in model.requests[0][0]["content"]
    assert "Ответы респондентов (JSON)" in model.requests[0][1]["content"]
    assert categorized[0].categories[0].label == "Цена"
    assert plan is not None
