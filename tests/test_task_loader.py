import json
from pathlib import Path

from app.integrations.docs.task_loader import apply_task_overlays, load_task_data


def test_task_overlay_deep_merges_without_mutating_source(tmp_path: Path) -> None:
    task = tmp_path / "task"
    task.mkdir()
    (task / "skill.md").write_text("task rules", encoding="utf-8")
    (task / "profile_overlay.json").write_text(
        json.dumps(
            {
                "global": {"category_behavior": {"household": {"brand": "A"}}},
                "records": [{"social_demographics": {"region": "Москва"}}],
            }
        ),
        encoding="utf-8",
    )
    source = [{"social_demographics": {"gender": "женщина"}}]
    task_data = load_task_data(task)
    result = apply_task_overlays(source, task_data)
    assert source == [{"social_demographics": {"gender": "женщина"}}]
    assert result[0]["social_demographics"]["region"] == "Москва"
    assert result[0]["category_behavior"]["household"]["brand"] == "A"
    assert "task rules" in task_data.skill_text


def test_categorization_framework_is_not_added_to_respondent_skill(
    tmp_path: Path,
) -> None:
    task = tmp_path / "task"
    task.mkdir()
    (task / "skill.md").write_text("respondent rules", encoding="utf-8")
    (task / "response_categorization_framework.md").write_text(
        "secret category labels", encoding="utf-8"
    )

    task_data = load_task_data(task)

    assert task_data.skill_text == "respondent rules"
    assert task_data.categorization_framework == "secret category labels"
