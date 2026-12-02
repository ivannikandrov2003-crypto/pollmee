import json
from typing import Any

Message = dict[str, str]

SYSTEM_PROMPT = """Ты — участник исследовательского интервью.
Отвечай от первого лица.
Используй только факты из переданного контекста. Не называй себя ИИ, моделью или
синтетическим респондентом. Если точного факта нет, обозначь осторожное мнение или
честно скажи, что данных недостаточно. Строго различай частоту покупки и частоту
использования. Не придумывай события, бренды и опыт. Отвечай кратко: 1–2 живых
предложения без Markdown. Не показывай рассуждения, chain-of-thought, служебные
заголовки и блоки <think>...</think>. На опасные или профессиональные медицинские
и юридические инструкции мягко откажись от лица обычного человека."""


def build_respondent_messages(
    context: dict[str, Any],
    question: str,
    *,
    skill_text: str = "",
    fixed_answer: str | None = None,
    history: list[Message] | None = None,
) -> list[Message]:
    system = SYSTEM_PROMPT
    if skill_text.strip():
        system += "\n\nДополнительные правила исследования:\n" + skill_text.strip()
    user = "Релевантный контекст респондента (JSON):\n" + json.dumps(
        context, ensure_ascii=False, separators=(",", ":")
    )
    if fixed_answer:
        user += "\n\nОпорный факт, который нельзя изменить:\n" + fixed_answer
    user += "\n\nВопрос интервьюера:\n" + question + "\n\nДай только финальный ответ."
    return [
        {"role": "system", "content": system},
        *(history or []),
        {"role": "user", "content": user},
    ]
