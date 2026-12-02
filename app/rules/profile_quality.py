"""Cohort-level checks for generated respondent profiles."""

from collections import Counter
from collections.abc import Iterable
from typing import Any

from app.rules.causal_validation import validate_profile

REQUIRED_PATHS: tuple[tuple[str, ...], ...] = (
    ("social_demographics", "age"),
    ("social_demographics", "life_stage"),
    ("social_demographics", "marital_status"),
    ("social_demographics", "children_count"),
    ("household", "household_size"),
    ("household", "main_shopper"),
    ("socioeconomics", "employment"),
    ("socioeconomics", "profession"),
    ("socioeconomics", "work_format"),
    ("socioeconomics", "work_schedule"),
    ("socioeconomics", "commute_time"),
    ("retail_profile", "available_offline_networks"),
    ("retail_profile", "retail_matrix"),
    ("behavioral_triggers", "event_response_profile"),
)


def missing_profile_fields(profile: dict[str, Any]) -> list[str]:
    return [
        ".".join(path)
        for path in REQUIRED_PATHS
        if _get(profile, *path) in (None, "", {}, [])
    ]


def assess_profile_quality(
    profiles: list[dict[str, Any]],
    *,
    unverified_profiles: Iterable[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Return machine-readable audit results without changing profiles."""
    missing_fields: Counter[str] = Counter()
    conflicts: Counter[str] = Counter()
    for profile in profiles if unverified_profiles is None else unverified_profiles:
        missing_fields.update(missing_profile_fields(profile))
        conflicts.update(warning.code for warning in validate_profile(profile))
    return {
        "status": "pass" if not missing_fields and not conflicts else "warning",
        "respondent_count": len(profiles),
        "missing_fields": dict(sorted(missing_fields.items())),
        "causal_conflicts": dict(sorted(conflicts.items())),
        "distributions": {
            "age_group": _distribution(profiles, "social_demographics", "age_group"),
            "city": _distribution(profiles, "social_demographics", "residence_region"),
            "employment": _distribution(profiles, "socioeconomics", "employment"),
            "work_format": _distribution(profiles, "socioeconomics", "work_format"),
        },
    }


def _get(profile: dict[str, Any], *path: str) -> Any:
    current: Any = profile
    for part in path:
        if not isinstance(current, dict):
            return None
        current = current.get(part)
    return current


def _distribution(
    profiles: list[dict[str, Any]], section: str, field: str
) -> dict[str, int]:
    counts = Counter(
        str(_get(profile, section, field) or "не указано") for profile in profiles
    )
    return dict(sorted(counts.items()))
