import json
from typing import Any

from app.core.errors import AccessError, ExternalServiceError
from app.domain.interview import Interview
from app.integrations.llm.base import ChatModel
from app.prompts.topic_prompt import TOPIC_GUARD_VERSION, topic_messages


class TopicGuard:
    def __init__(self, model: ChatModel | None) -> None:
        self.model = model

    async def check(
        self,
        interview: Interview,
        question: str,
        candidate_answers: list[str] | None = None,
    ) -> dict[str, Any]:
        if self.model is None:
            raise AccessError(503, "Проверка тематики недоступна. Подключите Ollama.")
        topic = interview.topic_snapshot
        if not topic:
            raise AccessError(403, "У исследования не назначена тематика.")
        history = [
            {"question": run.question, "summary": run.analysis.summary[:1500]}
            for run in interview.questions[-5:]
        ]
        messages = topic_messages(topic, question, history, candidate_answers)
        try:
            response = await self.model.generate(messages)
            content = response.content.strip()
            if content.startswith("```"):
                content = (
                    content.removeprefix("```json")
                    .removeprefix("```")
                    .removesuffix("```")
                    .strip()
                )
            payload = json.loads(content)
            if not isinstance(payload, dict) or payload.get("decision") not in {
                "allow",
                "deny",
                "clarify",
            }:
                raise ValueError("invalid decision")
            reason = payload.get("reason")
            if not isinstance(reason, str) or not reason.strip():
                raise ValueError("missing reason")
        except (ExternalServiceError, ValueError, TypeError) as exc:
            raise AccessError(
                503,
                "Не удалось проверить тематику. Вопрос не отправлен "
                "респондентам; повторите позже.",
            ) from exc
        decision = payload["decision"]
        if decision != "allow":
            prefix = (
                "Уточните вопрос"
                if decision == "clarify"
                else "Вопрос вне доступной тематики"
            )
            raise AccessError(422, f"{prefix}: {reason[:500]}")
        return {
            "version": TOPIC_GUARD_VERSION,
            "messages": messages,
            "response": response.content,
            "model": response.model,
            "provider": response.provider,
        }
