from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(slots=True, frozen=True)
class TaskData:
    directory: Path | None = None
    respondents_path: Path | None = None
    skill_text: str = ""
    categorization_framework: str = ""
    profile_overlay: dict[str, Any] = field(default_factory=dict)
    record_overlays: tuple[dict[str, Any], ...] = ()
    biography_overlays: dict[str, dict[str, Any]] = field(default_factory=dict)
