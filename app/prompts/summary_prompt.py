from app.domain.answer import Answer
from app.prompts.respondent_prompt import Message


def build_summary_messages(question: str, answers: list[Answer]) -> list[Message]:
    rows = "\n".join(f"- {answer.text}" for answer in answers)
    return [
        {
            "role": "system",
            "content": (
                "Суммируй ответы исследования на русском языке в 2–4 "
                "предложениях. Не придумывай факты."
            ),
        },
        {"role": "user", "content": f"Вопрос: {question}\n\nОтветы:\n{rows}"},
    ]
