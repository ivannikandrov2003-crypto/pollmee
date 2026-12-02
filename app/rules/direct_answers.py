from dataclasses import dataclass, field
from typing import Any

from app.domain.respondent import Respondent
from app.rules.context_selection import category_keys


@dataclass(slots=True, frozen=True)
class DirectAnswer:
    text: str
    context: dict[str, Any] = field(default_factory=dict)
    source: str = "direct_fact"


def _normalized(text: str) -> str:
    return text.lower().replace("ё", "е")


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _humanize_other(value: str, *, online: bool = False) -> str:
    if _normalized(value).strip() in {"прочее", "прочие", "другое", "other"}:
        return (
            "нишевые онлайн-магазины или маркетплейсы"
            if online
            else "локальные или небольшие магазины"
        )
    return value


def resolve_direct_answer(
    respondent: Respondent,
    question: str,
) -> DirectAnswer | None:
    q = _normalized(question)
    if any(marker in q for marker in ("почему", "объясни", "по какой причине")):
        return None
    profile = respondent.profile
    demographics = _dict(profile.get("social_demographics"))
    socioeconomic = _dict(profile.get("socioeconomics"))
    household = _dict(profile.get("household"))
    retail = _dict(profile.get("retail_profile"))

    if any(
        marker in q
        for marker in ("сколько вам лет", "ваш возраст", "возрастная группа")
    ):
        age = demographics.get("age") or demographics.get("age_group")
        if age:
            return DirectAnswer(f"Мой возраст: {age}.")
    if any(marker in q for marker in ("ваш пол", "вы мужчина", "вы женщина")):
        gender = demographics.get("gender")
        if gender:
            return DirectAnswer(f"Я {gender}.")
    if any(marker in q for marker in ("где жив", "регион", "город")):
        region = demographics.get("residence_region")
        settlement = demographics.get("settlement_type")
        if region:
            suffix = f", тип населённого пункта — {settlement}" if settlement else ""
            return DirectAnswer(f"Живу в регионе {region}{suffix}.")
    if any(marker in q for marker in ("професс", "кем работает", "занятост")):
        profession = socioeconomic.get("profession") or socioeconomic.get("employment")
        if profession:
            return DirectAnswer(f"Моя занятость: {profession}.")
    if any(
        marker in q for marker in ("график работ", "работаете 5/2", "работаете 2/2")
    ):
        schedule = socioeconomic.get("work_schedule")
        if schedule:
            return DirectAnswer(f"Мой рабочий график — {schedule}.")
    if any(marker in q for marker in ("удален", "удалён", "офис", "гибрид")):
        work_format = socioeconomic.get("work_format")
        if work_format:
            return DirectAnswer(f"Формат моей работы — {work_format}.")
    if any(marker in q for marker in ("личный доход", "сколько зарабаты")):
        income = socioeconomic.get("personal_income")
        if income:
            return DirectAnswer(f"Мой личный доход — {income}.")
    if any(marker in q for marker in ("сколько человек", "размер домохозяй")):
        size = household.get("household_size")
        if size:
            return DirectAnswer(f"Размер моего домохозяйства — {size}.")

    matrix = _dict(retail.get("retail_matrix"))
    if any(marker in q for marker in ("каком магазине", "какой магазин", "где покуп")):
        online = any(marker in q for marker in ("онлайн", "маркетплейс"))
        key = "primary_online_store" if online else "primary_offline_store"
        store = matrix.get(key) or retail.get(
            "favorite_marketplace" if online else "favorite_offline_retailer"
        )
        if store:
            return DirectAnswer(
                f"Обычно выбираю {_humanize_other(str(store), online=online)}."
            )

    asks_purchase_frequency = "как часто" in q and any(
        marker in q for marker in ("покуп", "берете", "берёте", "заказыва")
    )
    category_behavior = _dict(profile.get("category_behavior"))
    categories = category_keys(profile, question)
    # A single direct fact cannot answer an ambiguous or multi-category question.
    if len(categories) != 1:
        return None
    for category in categories:
        raw_values = category_behavior[category]
        values = _dict(raw_values)
        context = {"category": category}
        if asks_purchase_frequency and values.get("purchase_frequency"):
            return DirectAnswer(
                f"Покупаю такие товары {values['purchase_frequency']}.", context
            )
        if "сколько" in q and any(word in q for word in ("тра", "бюджет")):
            if values.get("average_spend"):
                return DirectAnswer(f"Обычно трачу {values['average_spend']}.", context)
        if any(word in q for word in ("бренд", "марку", "марка")):
            brand = values.get("main_brand") or values.get("preferred_brand")
            if brand:
                return DirectAnswer(f"Чаще беру {brand}.", context)
    return None
