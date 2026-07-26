from dataclasses import dataclass
from typing import Any


@dataclass(slots=True, frozen=True)
class ConflictWarning:
    code: str
    message: str
    risk_level: str = "medium"


def validate_profile(profile: dict[str, Any]) -> list[ConflictWarning]:
    warnings: list[ConflictWarning] = []
    literacy = str(profile.get("personality", {}).get("digital_literacy", "")).lower()
    marketplace = str(
        profile.get("media_profile", {}).get("marketplace_usage", "")
    ).lower()
    if "низ" in literacy and any(word in marketplace for word in ("ежеднев", "еженед")):
        warnings.append(
            ConflictWarning(
                "digital-marketplace",
                "Low digital literacy conflicts with frequent marketplace usage",
                "high",
            )
        )
    return warnings
