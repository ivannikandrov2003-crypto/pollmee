from app.domain.analysis import AnalysisResult
from app.domain.answer import Answer
from app.integrations.llm.base import ChatModel
from app.prompts.summary_prompt import build_summary_messages
from app.rules.chart_repair import build_categorical_chart


class AnalyzeAnswers:
    def __init__(self, model: ChatModel | None = None) -> None:
        self.model = model

    async def execute(self, question: str, answers: list[Answer]) -> AnalysisResult:
        chart = build_categorical_chart(answers, "Распределение ответов")
        if not answers:
            return AnalysisResult("Ответов пока нет.", chart)
        if self.model is not None:
            response = await self.model.generate(
                build_summary_messages(question, answers)
            )
            summary = response.content.strip()
            if summary:
                return AnalysisResult(
                    summary, chart, "llm", response.model, response.provider
                )
        unique = len({answer.text for answer in answers})
        summary = (
            f"Получено {len(answers)} ответов. "
            f"В них выделяется {unique} различных формулировок или позиций."
        )
        return AnalysisResult(summary, chart, "rules_fallback", provider="rules")
