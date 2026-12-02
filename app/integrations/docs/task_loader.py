import copy
import json
from pathlib import Path
from typing import Any

from app.domain.task import TaskData


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip() if path.is_file() else ""


def _deep_merge(target: dict[str, Any], overlay: dict[str, Any]) -> None:
    for key, value in overlay.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            _deep_merge(target[key], value)
        else:
            target[key] = copy.deepcopy(value)


def load_task_data(
    task_dir: str | Path | None, *, base_skill: Path | None = None
) -> TaskData:
    base = _read_text(base_skill) if base_skill else ""
    if not task_dir:
        return TaskData(skill_text=base)
    directory = Path(task_dir).expanduser().resolve()
    if not directory.is_dir():
        raise ValueError(f"Task directory does not exist: {directory}")
    parts = [
        base,
        _read_text(directory / "skill.md"),
        _read_text(directory / "additional_context.md"),
    ]
    framework = _read_text(directory / "response_categorization_framework.md")
    overlay: dict[str, Any] = {}
    records: tuple[dict[str, Any], ...] = ()
    biography_overlays: dict[str, dict[str, Any]] = {}
    overlay_path = directory / "profile_overlay.json"
    if overlay_path.is_file():
        payload = json.loads(overlay_path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("profile_overlay.json must contain an object")
        overlay = payload.get(
            "global",
            {key: value for key, value in payload.items() if key != "records"},
        )
        raw_records = payload.get("records", [])
        if not isinstance(overlay, dict) or not isinstance(raw_records, (list, dict)):
            raise ValueError("Invalid profile overlay structure")
        if isinstance(raw_records, dict):
            if not all(isinstance(item, dict) for item in raw_records.values()):
                raise ValueError("Biography overlays must be objects")
            biography_overlays = raw_records
        else:
            records = tuple(
                item if isinstance(item, dict) else {} for item in raw_records
            )
    respondents = directory / "respondents.json"
    return TaskData(
        directory=directory,
        respondents_path=respondents if respondents.is_file() else None,
        skill_text="\n\n---\n\n".join(part for part in parts if part),
        categorization_framework=framework,
        profile_overlay=overlay,
        record_overlays=records,
        biography_overlays=biography_overlays,
    )


def apply_task_overlays(
    profiles: list[dict[str, Any]], task_data: TaskData
) -> list[dict[str, Any]]:
    result = copy.deepcopy(profiles)
    for index, profile in enumerate(result):
        biography_id = str(profile.get("respondent_id") or "")
        _deep_merge(profile, task_data.profile_overlay)
        if index < len(task_data.record_overlays):
            _deep_merge(profile, task_data.record_overlays[index])
        if biography_id in task_data.biography_overlays:
            _deep_merge(profile, task_data.biography_overlays[biography_id])
    return result


def parse_respondents(contents: bytes, path: Path) -> list[dict[str, Any]]:
    payload = json.loads(contents)
    records = payload.get("records") if isinstance(payload, dict) else payload
    if not isinstance(records, list) or not all(
        isinstance(item, dict) for item in records
    ):
        raise ValueError(f"{path} must contain a records array")
    return records
