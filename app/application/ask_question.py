import asyncio
from pathlib import Path
from uuid import uuid4

from app.application.analyze_answers import AnalyzeAnswers
from app.application.answer_generator import AnswerGenerator
from app.application.categorize_answers import CategorizeAnswers
from app.core.errors import InterviewNotFoundError, InvalidInterviewStateError
from app.domain.answer import Answer
from app.domain.interview import QuestionRun
from app.integrations.docs.task_loader import load_task_data
from app.integrations.storage.memory import InterviewStorage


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
    ) -> None:
        self.storage = storage
        self.answer_generator = answer_generator
        self.categorizer = categorizer
        self.analyzer = analyzer
        self.concurrency = concurrency
        self.skill_path = skill_path

    async def execute(self, interview_id: str, question: str) -> QuestionRun:
        interview = await self.storage.get(interview_id)
        if interview is None:
            raise InterviewNotFoundError(f"Interview {interview_id} was not found")
        if interview.status != "active":
            raise InvalidInterviewStateError("Interview is not active")
        task = load_task_data(interview.task_dir, base_skill=self.skill_path)
        semaphore = asyncio.Semaphore(self.concurrency)

        async def generate(index: int) -> tuple[int, Answer]:
            async with semaphore:
                answer = await self.answer_generator.generate(
                    interview.respondents[index], question, skill_text=task.skill_text
                )
                return index, answer

        indexed = await asyncio.gather(
            *(generate(index) for index in range(len(interview.respondents)))
        )
        answers = [answer for _, answer in sorted(indexed)]
        answers, categorization_plan = await self.categorizer.execute(question, answers)
        analysis = await self.analyzer.execute(question, answers)
        run = QuestionRun(
            id=str(uuid4()),
            question=question,
            answers=answers,
            analysis=analysis,
            categorization_plan=categorization_plan,
        )
        interview.add_question(run)
        await self.storage.save(interview)
        return run
