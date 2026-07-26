import json
from dataclasses import asdict

from app.domain.answer import Answer
from app.domain.categorization import CategorizationPlan
from app.prompts.respondent_prompt import Message


def build_categorization_plan_messages(question: str, framework: str) -> list[Message]:
    return [
        {
            "role": "system",
            "content": (
                "Ты проектируешь схему категоризации ответов исследовательского "
                "интервью. Выбери только относящуюся к вопросу часть системы "
                "категоризации. Разделяй составной вопрос на независимые измерения, "
                "чтобы не создавать комбинированные категории. Используй режим "
                "'single' или 'multi'. Дословно сохраняй русские названия категорий "
                "из системы. Идентификаторы должны быть короткими, в snake_case; "
                "допустимы русские или латинские буквы. Не добавляй описания и "
                "не относящиеся к вопросу категории. Если ответ может не подходить "
                "ни к одной категории, добавь категорию 'Другое'. Верни только "
                "валидный компактный JSON без Markdown:\n"
                '{"question_type":"...",'
                '"dimensions":[{"id":"snake_case","label":"...",'
                '"mode":"single","categories":[{"id":"snake_case",'
                '"label":"..."}]}]}'
            ),
        },
        {
            "role": "user",
            "content": (
                f"Вопрос интервьюера:\n{question}\n\n"
                f"Система категоризации ответов:\n{framework}"
            ),
        },
    ]


def build_answer_classification_messages(
    question: str,
    answers: list[Answer],
    plan: CategorizationPlan,
) -> list[Message]:
    answer_rows = [
        {"respondent_id": answer.respondent_id, "text": answer.text}
        for answer in answers
    ]
    return [
        {
            "role": "system",
            "content": (
                "Классифицируй каждый ответ строго по переданному плану. "
                "Не меняй текст ответа и не создавай новые dimension_id или "
                "category_id. Для mode='single' выбери не более одной категории, "
                "для mode='multi' можно выбрать несколько. Не назначай категорию, "
                "если в ответе нет достаточных оснований. confidence — число от "
                "0 до 1. Верни только валидный JSON без Markdown:\n"
                '{"answers":[{"respondent_id":"...",'
                '"categories":[{"dimension_id":"...",'
                '"category_ids":["..."],"confidence":0.9}]}]}'
            ),
        },
        {
            "role": "user",
            "content": (
                f"Вопрос:\n{question}\n\n"
                "План категоризации (JSON):\n"
                + json.dumps(asdict(plan), ensure_ascii=False, separators=(",", ":"))
                + "\n\nОтветы (JSON):\n"
                + json.dumps(answer_rows, ensure_ascii=False, separators=(",", ":"))
            ),
        },
    ]


def build_direct_categorization_messages(
    question: str,
    answers: list[Answer],
) -> list[Message]:
    answer_rows = [
        {"respondent_id": answer.respondent_id, "text": answer.text}
        for answer in answers
    ]
    return [
        {
            "role": "system",
            "content": (
                "Категоризируй ответы респондентов на вопрос исследовательского "
                "интервью. Самостоятельно сформируй только категории, относящиеся "
                "к вопросу. Не создавай комбинированные категории: цена, промо, "
                "вкус, состав, бренд, свежесть и другие критерии должны быть "
                "отдельными категориями. Один ответ может относиться к нескольким "
                "категориям. Назначай категорию только при наличии явного основания "
                "в тексте. Названия категорий формулируй на русском языке. "
                "Идентификаторы делай короткими в snake_case. Верни только "
                "компактный валидный JSON без Markdown и рассуждений в формате: "
                '{"categories":[{"id":"...","label":"..."}],'
                '"answers":[{"respondent_id":"...",'
                '"category_ids":["..."],"confidence":0.9}]}'
            ),
        },
        {
            "role": "user",
            "content": (
                f"Вопрос интервьюера:\n{question}\n\n"
                "Ответы респондентов (JSON):\n"
                + json.dumps(answer_rows, ensure_ascii=False, separators=(",", ":"))
            ),
        },
    ]
