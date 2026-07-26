import asyncio
from pathlib import Path

from app.application.generate_respondents import GenerateRespondents
from app.application.start_interview import StartInterview
from app.core.config import Settings
from app.integrations.storage.memory import MemoryInterviewStorage


def test_empty_docs_dir_is_not_treated_as_current_directory() -> None:
    settings = Settings(_env_file=None, NEURO_RESPONDENT_DOCS_DIR="")

    assert settings.docs_dir is None


def test_uses_configured_docs_dir_as_default_task_dir(tmp_path: Path) -> None:
    task_dir = tmp_path / "default-task"
    task_dir.mkdir()
    settings = Settings(
        docs_dir=task_dir,
        skill_path=tmp_path / "missing-skill.md",
        respondents_path=tmp_path / "missing-respondents.json",
    )
    use_case = StartInterview(
        MemoryInterviewStorage(), GenerateRespondents(settings), settings
    )

    interview = asyncio.run(use_case.execute(1, seed=42))

    assert interview.task_dir == str(task_dir.resolve())


def test_explicit_task_dir_overrides_configured_default(tmp_path: Path) -> None:
    default_dir = tmp_path / "default-task"
    explicit_dir = tmp_path / "explicit-task"
    default_dir.mkdir()
    explicit_dir.mkdir()
    settings = Settings(
        docs_dir=default_dir,
        skill_path=tmp_path / "missing-skill.md",
        respondents_path=tmp_path / "missing-respondents.json",
    )
    use_case = StartInterview(
        MemoryInterviewStorage(), GenerateRespondents(settings), settings
    )

    interview = asyncio.run(
        use_case.execute(1, seed=42, task_dir=str(explicit_dir))
    )

    assert interview.task_dir == str(explicit_dir.resolve())
