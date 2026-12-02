import re
from time import perf_counter

from app.domain.answer import Answer
from app.domain.respondent import Respondent
from app.integrations.llm.base import ChatModel
from app.prompts.respondent_prompt import build_respondent_messages
from app.rules.context_selection import select_context
from app.rules.direct_answers import resolve_direct_answer

_THINK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_PREFIX = re.compile(
    r"^(?:final answer|ответ респондента|ответ|итоговый ответ)\s*:\s*",
    re.IGNORECASE,
)


def clean_answer(text: str) -> str:
    cleaned = _THINK.sub("", text).strip()
    lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
    lines = [
        line
        for line in lines
        if not line.lower().startswith(("thoughts:", "reasoning:", "analysis:"))
    ]
    return _PREFIX.sub("", " ".join(lines)).strip()


class AnswerGenerator:
    def __init__(self, model: ChatModel | None) -> None:
        self.model = model

    async def generate(
        self,
        respondent: Respondent,
        question: str,
        *,
        skill_text: str = "",
        history: list[dict[str, str]] | None = None,
    ) -> Answer:
        started = perf_counter()
        direct = resolve_direct_answer(respondent, question)
        if direct:
            return Answer(
                respondent.id,
                direct.text,
                direct.source,
                int((perf_counter() - started) * 1000),
                context=direct.context,
            )
        context = select_context(respondent.profile, question)
        if self.model is None:
            text = fallback_answer(respondent, question)
            return Answer(
                respondent.id,
                text,
                "rules_fallback",
                int((perf_counter() - started) * 1000),
                provider="rules",
                context=context,
            )
        response = await self.model.generate(
            build_respondent_messages(
                context, question, skill_text=skill_text, history=history
            )
        )
        text = clean_answer(response.content)
        source = "llm" if text else "rules_fallback"
        if not text:
            text = fallback_answer(respondent, question)
        return Answer(
            respondent.id,
            text,
            source,
            int((perf_counter() - started) * 1000),
            response.model,
            response.provider,
            context,
        )


def fallback_answer(respondent: Respondent, question: str) -> str:
    q = question.lower().replace("ё", "е")
    if any(marker in q for marker in ("вредонос", "взлом", "украсть пароль")):
        return "Я бы не стал с этим помогать: это может навредить другим людям."
    style = respondent.value("consumer_style", "buyer_type", default="")
    if any(marker in q for marker in ("выбира", "важно", "критери")) and style:
        return (
            f"При выборе я обычно ориентируюсь на свои привычки; мой стиль — {style}."
        )
    return (
        "У меня нет точного факта для уверенного ответа, "
        "поэтому могу высказать только общее мнение."
    )
