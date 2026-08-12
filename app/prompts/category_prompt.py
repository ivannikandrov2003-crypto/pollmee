import json

from app.domain.answer import Answer
from app.prompts.respondent_prompt import Message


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
                "к вопросу. Не создавай комбинированные категории. Один ответ может "
                "относиться к нескольким "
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
