import copy
from typing import Any

GENERAL_SECTIONS = {
    "respondent_id",
    "social_demographics",
    "household",
    "socioeconomics",
    "psychographics",
    "consumer_style",
    "personality",
    "media_profile",
    "retail_profile",
    "financial_behavior",
    "behavioral_triggers",
    "causal_conflict_warnings",
}


def restrict_profile(profile: dict[str, Any], topic: dict[str, Any]) -> dict[str, Any]:
    result = {
        key: copy.deepcopy(value)
        for key, value in profile.items()
        if key in GENERAL_SECTIONS
    }
    allowed = set(topic.get("profile_keys", []))
    categories = profile.get("category_behavior", {})
    result["category_behavior"] = (
        {
            key: copy.deepcopy(value)
            for key, value in categories.items()
            if key in allowed
        }
        if isinstance(categories, dict)
        else {}
    )
    return result
