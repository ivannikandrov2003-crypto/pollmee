import re
from typing import Any, cast

GENERAL_SECTIONS = (
    "social_demographics",
    "household",
    "socioeconomics",
    "psychographics",
    "consumer_style",
    "personality",
)
STORE_MARKERS = ("магазин", "ритейл", "сеть", "маркетплейс", "достав")
PRICE_MARKERS = ("цен", "скид", "акци", "бюджет", "доход", "дорог", "дешев")


def _clean(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: cleaned
            for key, item in value.items()
            if key != "causal_conflict_warnings"
            and (cleaned := _clean(item)) not in ({}, [], None, "", "-")
        }
    if isinstance(value, list):
        return [
            cleaned for item in value if (cleaned := _clean(item)) not in (None, "")
        ]
    return value


def category_keys(profile: dict[str, Any], question: str) -> list[str]:
    behavior = profile.get("category_behavior", {})
    if not isinstance(behavior, dict):
        return []
    q = question.lower().replace("ё", "е")
    generic_words = {"товары", "продукты", "категория", "категории"}
    matched = [
        key
        for key in behavior
        if key.lower().replace("_", " ") in q
        or any(
            part[:5] in q
            for part in re.findall(r"\w+", key.lower().replace("ё", "е"))
            if len(part) >= 4 and part not in generic_words
        )
    ]
    category_question = any(
        marker in q
        for marker in ("товар", "категор", "бренд", "марку", "покупаете", "формат")
    )
    if not matched and category_question and len(behavior) == 1:
        matched = list(behavior)
    return matched


def select_context(profile: dict[str, Any], question: str) -> dict[str, Any]:
    q = question.lower().replace("ё", "е")
    categories = category_keys(profile, question)
    store = any(marker in q for marker in STORE_MARKERS)
    price = any(marker in q for marker in PRICE_MARKERS)
    specific = bool(categories or store or price)
    result: dict[str, Any] = {
        "context_selection": {
            "mode": "relevant_only" if specific else "general_profile",
            "category_blocks": categories,
            "store_question": store,
            "price_or_promo_question": price,
        }
    }
    for section in GENERAL_SECTIONS:
        if section in profile:
            result[section] = profile[section]
    if store and "retail_profile" in profile:
        result["retail_profile"] = profile["retail_profile"]
    if price and "financial_behavior" in profile:
        result["financial_behavior"] = profile["financial_behavior"]
    if categories:
        behavior = profile.get("category_behavior", {})
        result["category_behavior"] = {key: behavior[key] for key in categories}
    if not specific:
        known = set(GENERAL_SECTIONS) | {
            "respondent_id",
            "category_behavior",
            "retail_profile",
            "financial_behavior",
            "causal_conflict_warnings",
        }
        additional = {key: value for key, value in profile.items() if key not in known}
        if additional:
            result["additional_profile"] = additional
    return cast(dict[str, Any], _clean(result))
