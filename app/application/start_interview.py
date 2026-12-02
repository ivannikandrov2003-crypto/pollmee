from secrets import randbits
from typing import Any
from uuid import uuid4

from app.application.generate_respondents import GenerateRespondents
from app.application.provenance import code_versions, fingerprint, model_settings
from app.core.config import Settings
from app.domain.interview import Interview
from app.domain.task import TaskData
from app.integrations.docs.task_loader import load_task_data
from app.integrations.storage.base import InterviewStorage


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
        title: str = "Новое исследование",
        objective: str = "",
        audience: str = "",
        company_id: str | None = None,
        created_by: str | None = None,
        scope: dict[str, Any] | None = None,
    ) -> Interview:
        effective_task_dir = (
            task_dir if task_dir is not None else self.settings.docs_dir
        )
        task_data = load_task_data(
            effective_task_dir, base_skill=self.settings.skill_path
        )
        actual_seed = seed if seed is not None else randbits(32)
        respondents = self.generator.execute(
            respondent_count, seed=actual_seed, task_data=task_data
        )
        if scope:
            from app.rules.topic_scope import restrict_profile

            for respondent in respondents:
                respondent.profile = restrict_profile(respondent.profile, scope)
            base = self.settings.skill_path
            generic_skill = base.read_text(encoding="utf-8") if base.is_file() else ""
            # Global research documents may contain other paid categories.
            task_data = TaskData(
                skill_text=generic_skill
                + "\n\nГраницы исследования:\n"
                + scope["rules"]
            )
        interview = Interview(
            id=str(uuid4()),
            respondents=respondents,
            company_id=company_id,
            topic_id=scope["id"] if scope else None,
            created_by=created_by,
            topic_snapshot=scope or {},
            title=title.strip() or "Новое исследование",
            objective=objective.strip(),
            audience=audience.strip(),
            seed=actual_seed,
            task_snapshot=task_data,
            provenance={
                "schema_version": 1,
                "seed": actual_seed,
                "versions": code_versions(),
                "model_settings": model_settings(self.settings),
                "profiles_sha256": fingerprint([item.profile for item in respondents]),
                "skill_text": task_data.skill_text,
                "categorization_framework": task_data.categorization_framework,
            },
            task_dir=(
                str(task_data.directory) if task_data.directory is not None else None
            ),
        )
        await self.storage.save(interview)
        return interview
