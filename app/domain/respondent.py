from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class Respondent:
    id: str
    profile: dict[str, Any] = field(default_factory=dict)

    def value(self, *path: str, default: str = "не указано") -> str:
        current: Any = self.profile
        for part in path:
            if not isinstance(current, dict) or part not in current:
                return default
            current = current[part]
        if current in (None, "", "-"):
            return default
        return str(current)
