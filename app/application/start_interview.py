from uuid import uuid4

from app.application.generate_respondents import GenerateRespondents
from app.core.config import Settings
from app.domain.interview import Interview
from app.integrations.docs.task_loader import load_task_data
from app.integrations.storage.memory import InterviewStorage


class StartInterview:
    def __init__(
        self,
        storage: InterviewStorage,
        generator: GenerateRespondents,
        settings: Settings,
    ) -> None:
        self.storage = storage
        self.generator = generator
        self.settings = settings

    async def execute(
        self,
        respondent_count: int,
        *,
        seed: int | None = None,
        task_dir: str | None = None,
    ) -> Interview:
        effective_task_dir = (
            task_dir if task_dir is not None else self.settings.docs_dir
        )
        task_data = load_task_data(
            effective_task_dir, base_skill=self.settings.skill_path
        )
        respondents = self.generator.execute(
            respondent_count, seed=seed, task_data=task_data
        )
        interview = Interview(
            id=str(uuid4()),
            respondents=respondents,
            task_dir=(
                str(task_data.directory) if task_data.directory is not None else None
            ),
        )
        await self.storage.save(interview)
        return interview
