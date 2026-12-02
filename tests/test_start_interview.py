import asyncio
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from app.application import generate_respondents
from app.application.generate_respondents import GenerateRespondents
from app.application.start_interview import StartInterview
from app.core.config import Settings
from app.core.errors import InsufficientBiographiesError
from app.integrations.docs.task_loader import load_task_data
from app.integrations.storage.memory import MemoryInterviewStorage
from app.rules.profile_generation import generate_profiles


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


def test_catalog_validates_after_overlays_and_reuses_biographies(
    tmp_path: Path,
) -> None:
    source = tmp_path / "respondents.json"
    profiles = generate_profiles(3, seed=42)
    profiles[2].pop("behavioral_triggers")
    source.write_text(json.dumps(profiles), encoding="utf-8")
    overrides = tmp_path / "profile_overlay.json"
    overrides.write_text(
        json.dumps({
            "records": {"respondent_001": {"social_demographics": {"age": 1}}},
        }),
        encoding="utf-8",
    )
    generator = GenerateRespondents(Settings(_env_file=None))
    task = load_task_data(tmp_path)
    with patch.object(
        generate_respondents,
        "validate_profile",
        wraps=generate_respondents.validate_profile,
    ) as validate:
        first = generator.execute(1, seed=42, task_data=task)[0]
        assert first.biography_id == "respondent_002"
        assert first.profile["respondent_id"] == first.id == "respondent_001"
        assert validate.call_count == 2
        first.profile["social_demographics"]["age"] = 99

        second = generator.execute(1, seed=7, task_data=task)[0]
        assert second.profile["social_demographics"]["age"] == (
            profiles[1]["social_demographics"]["age"]
        )
        with pytest.raises(InsufficientBiographiesError, match="Доступно.*1"):
            generator.execute(2, seed=42, task_data=task)
        assert validate.call_count == 2

        overrides.unlink()
        task = load_task_data(tmp_path)
        restored = generator.execute(2, seed=42, task_data=task)
        assert {respondent.biography_id for respondent in restored} == {
            "respondent_001", "respondent_002",
        }
        assert validate.call_count == 4

        profiles[0]["social_demographics"].update({
            "life_stage": "родитель без партнёра с детьми",
            "marital_status": ["не в отношениях"],
        })
        source.write_text(json.dumps(profiles), encoding="utf-8")
        with pytest.raises(InsufficientBiographiesError, match="Доступно.*1"):
            generator.execute(2, seed=42, task_data=task)
        assert validate.call_count == 6
