import asyncio
import copy
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.application.analyze_answers import AnalyzeAnswers
from app.application.answer_generator import AnswerGenerator
from app.application.categorize_answers import CategorizeAnswers
from app.application.provenance import code_versions
from app.core.errors import InterviewNotFoundError, InvalidInterviewStateError
from app.domain.answer import Answer
from app.domain.interview import QuestionRun
from app.integrations.docs.task_loader import load_task_data
from app.integrations.llm.tracing import capture_calls
from app.integrations.storage.base import InterviewStorage


class AskQuestion:
    def __init__(
        self,
        storage: InterviewStorage,
        answer_generator: AnswerGenerator,
        categorizer: CategorizeAnswers,
        analyzer: AnalyzeAnswers,
        *,
        concurrency: int,
        skill_path: Path,
        model_config: dict[str, Any] | None = None,
    ) -> None:
        self.storage = storage
        self.answer_generator = answer_generator
        self.categorizer = categorizer
        self.analyzer = analyzer
        self.concurrency = concurrency
        self.semaphore = asyncio.Semaphore(concurrency)
        self.skill_path = skill_path
        self.model_config = copy.deepcopy(model_config or {})
        self.versions = code_versions()

    async def execute(
        self,
        interview_id: str,
        question: str,
        *,
        created_by: str | None = None,
        author_name: str = "",
        before_save: Callable[[], object] | None = None,
        topic_check: dict[str, Any] | None = None,
    ) -> QuestionRun:
        interview = await self.storage.get(interview_id)
        if interview is None:
            raise InterviewNotFoundError(f"Interview {interview_id} was not found")
        if interview.status != "active":
            raise InvalidInterviewStateError("Interview is not active")
        task = interview.task_snapshot or load_task_data(
            interview.task_dir, base_skill=self.skill_path
        )
        semaphore = self.semaphore

        async def generate(index: int) -> tuple[int, Answer]:
            async with semaphore:
                respondent = interview.respondents[index]
                history: list[dict[str, str]] = []
                for previous in interview.questions[-5:]:
                    own = next(
                        (
                            a
                            for a in previous.answers
                            if a.respondent_id == respondent.id
                        ),
                        None,
                    )
                    if own:
                        history.extend(
                            [
                                {"role": "user", "content": previous.question},
                                {"role": "assistant", "content": own.text},
                            ]
                        )
                answer = await self.answer_generator.generate(
                    respondent,
                    question,
                    skill_text=task.skill_text,
                    history=history,
                )
                return index, answer

        with capture_calls() as calls:
            indexed = await asyncio.gather(
                *(generate(index) for index in range(len(interview.respondents)))
            )
            answers = [answer for _, answer in sorted(indexed)]
            plan = await self.categorizer.build_plan(
                question, task.categorization_framework
            )
            if task.categorization_framework.strip() and plan is None:
                # Do not invent a replacement taxonomy when a framework failed.
                categorization_plan = None
            else:
                answers, categorization_plan = await self.categorizer.execute(
                    question, answers, plan
                )
            analysis = await self.analyzer.execute(question, answers)
            run = QuestionRun(
                id=str(uuid4()),
                question=question,
                answers=answers,
                analysis=analysis,
                categorization_plan=categorization_plan,
                created_by=created_by,
                author_name=author_name,
            )
        run.provenance = {
            "schema_version": 1,
            "seed": interview.seed,
            "profiles_sha256": interview.provenance.get("profiles_sha256"),
            "versions": copy.deepcopy(self.versions),
            "model_settings": copy.deepcopy(self.model_config),
            "skill_text": task.skill_text,
            "categorization_framework": task.categorization_framework,
            "llm_calls": calls,
            "topic_check": topic_check,
            "uncategorized_respondents": sum(not item.categories for item in answers),
            "categorization_mode": (
                "framework" if task.categorization_framework.strip() else "automatic"
            ),
        }
        if before_save is not None:
            before_save()
        await self.storage.append_question(interview_id, run)
        return run
