from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class Respondent:
    id: str
    profile: dict[str, Any] = field(default_factory=dict)
    biography_id: str | None = None

    def value(self, *path: str, default: str = "не указано") -> str:
        current: Any = self.profile
        for part in path:
            if not isinstance(current, dict) or part not in current:
                return default
            current = current[part]
        if current in (None, "", "-"):
            return default
        return str(current)


@dataclass(slots=True, frozen=True)
class RespondentBiography:
    id: str
    _profile: dict[str, Any]

    def instantiate(self, respondent_id: str) -> Respondent:
        profile = deepcopy(self._profile)
        profile["respondent_id"] = respondent_id
        return Respondent(respondent_id, profile, biography_id=self.id)
