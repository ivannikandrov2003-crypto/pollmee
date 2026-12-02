"""Detect contradictions that make a synthetic profile unreliable."""

import re
from dataclasses import dataclass
from typing import Any

from app.rules.profile_constraints import WORK_FORMATS, WORK_SCHEDULES


@dataclass(slots=True, frozen=True)
class ConflictWarning:
    code: str
    message: str
    risk_level: str = "medium"


def validate_profile(profile: dict[str, Any]) -> list[ConflictWarning]:
    warnings: list[ConflictWarning] = []
    demographics = _section(profile, "social_demographics")
    socioeconomic = _section(profile, "socioeconomics")
    retail = _section(profile, "retail_profile")
    age = demographics.get("age")
    profession = str(socioeconomic.get("profession", "")).lower()
    employment = str(socioeconomic.get("employment", ""))
    work_format = socioeconomic.get("work_format")
    schedule = socioeconomic.get("work_schedule")
    commute = socioeconomic.get("commute_time")
    if isinstance(age, bool) or not isinstance(age, int) or not 18 <= age <= 100:
        warnings.append(
            ConflictWarning(
                "invalid-age", "Возраст должен быть от 18 до 100 лет.", "high"
            )
        )
    elif demographics.get("age_group") != _age_group(age):
        warnings.append(
            ConflictWarning(
                "age-group-mismatch",
                "Возраст не совпадает с возрастной группой.",
                "high",
            )
        )
    if "пенсионер" in profession and isinstance(age, int) and age < 55:
        warnings.append(
            ConflictWarning(
                "early-pensioner",
                "Пенсионер младше 55 лет требует отдельного основания.",
                "high",
            )
        )
    if profession == "студент" and isinstance(age, int) and age > 35:
        warnings.append(
            ConflictWarning(
                "age-student-mismatch",
                "Возраст студента требует отдельного основания.",
                "medium",
            )
        )
    inactive = employment in {"учится", "пенсия", "временно не работает", "не работает"}
    if inactive and (
        work_format != "не работает"
        or schedule != "нет рабочего графика"
        or commute != "не ездит на работу"
    ):
        warnings.append(
            ConflictWarning(
                "non-working-work-context",
                "Неработающий респондент не должен иметь график или дорогу на работу.",
                "high",
            )
        )
    if work_format == "удалённо" and commute != "не ездит на работу":
        warnings.append(
            ConflictWarning(
                "remote-commute",
                "Удалённая работа не сочетается с дорогой на работу.",
                "high",
            )
        )
    if (
        work_format == "разъездная работа"
        and commute != "в пути большую часть рабочего дня"
    ):
        warnings.append(
            ConflictWarning(
                "mobile-work-commute",
                "Разъездная работа требует соответствующей дороги.",
                "high",
            )
        )
    if work_format == "не работает" and not inactive:
        warnings.append(
            ConflictWarning(
                "working-without-work-format",
                "Работающий респондент не может иметь формат «не работает».",
                "high",
            )
        )
    _validate_household(profile, warnings)
    _validate_profession(socioeconomic, warnings)
    _validate_retail(retail, warnings)
    _validate_digital(profile, warnings)
    return warnings


def _section(profile: dict[str, Any], name: str) -> dict[str, Any]:
    value = profile.get(name)
    return value if isinstance(value, dict) else {}


def _age_group(age: int) -> str:
    if age <= 24:
        return "18–24"
    if age <= 34:
        return "25–34"
    if age <= 44:
        return "35–44"
    if age <= 59:
        return "45–59"
    return "60+"


def _validate_retail(retail: dict[str, Any], warnings: list[ConflictWarning]) -> None:
    matrix = retail.get("retail_matrix")
    matrix = matrix if isinstance(matrix, dict) else {}
    available = retail.get("available_offline_networks")
    if (
        isinstance(available, list)
        and matrix.get("primary_offline_store") not in available
    ):
        warnings.append(
            ConflictWarning(
                "unavailable-primary-store",
                "Основной магазин недоступен в городе респондента.",
                "high",
            )
        )
    usage = retail.get("channel_usage")
    usage = usage if isinstance(usage, dict) else {}
    if (
        retail.get("quick_commerce_available") is False
        and usage.get("быстрая доставка") != "не использует"
    ):
        warnings.append(
            ConflictWarning(
                "unavailable-quick-delivery",
                "Респондент использует недоступную быструю доставку.",
                "high",
            )
        )
    if (
        retail.get("store_delivery_available") is False
        and usage.get("доставка из магазинов") != "не использует"
    ):
        warnings.append(
            ConflictWarning(
                "unavailable-store-delivery",
                "Респондент использует недоступную доставку из магазина.",
                "high",
            )
        )
    delivery_used = any(
        usage.get(channel) not in (None, "", "не использует")
        for channel in ("быстрая доставка", "доставка из магазинов")
    )
    if isinstance(retail.get("fmcg_online_penetration"), bool) and (
        retail["fmcg_online_penetration"] != delivery_used
    ):
        warnings.append(
            ConflictWarning(
                "delivery-penetration-mismatch",
                "Признак онлайн-покупок продуктов не совпадает с "
                "использованием доставки.",
                "high",
            )
        )
    purchase_format = str(retail.get("main_purchase_format", ""))
    if "доставка" in purchase_format and not delivery_used:
        warnings.append(
            ConflictWarning(
                "purchase-format-delivery",
                "Доставка указана в формате покупок, но не используется "
                "ни один её канал.",
                "high",
            )
        )
    online_used = delivery_used or usage.get("маркетплейсы") not in (
        None,
        "",
        "не использует",
    )
    if "онлайн" in purchase_format and not online_used:
        warnings.append(
            ConflictWarning(
                "purchase-format-online",
                "Онлайн-формат покупок указан при отсутствии "
                "используемых онлайн-каналов.",
                "high",
            )
        )


def _validate_digital(profile: dict[str, Any], warnings: list[ConflictWarning]) -> None:
    retail = _section(profile, "retail_profile")
    channels = _section(retail, "channel_usage")
    usage = channels.get("маркетплейсы")
    media_usage = _section(profile, "media_profile").get("marketplace_usage")
    online_frequency = retail.get("online_purchase_frequency")
    known = [value for value in (usage, media_usage, online_frequency) if value]
    if len(set(str(value) for value in known)) > 1:
        warnings.append(
            ConflictWarning(
                "marketplace-frequency-mismatch",
                "Частота покупок на маркетплейсах различается в разделах профиля.",
                "high",
            )
        )
    if usage == "не использует":
        role = _section(retail, "shopping_context").get("online_role")
        if role and role != "не использует":
            warnings.append(
                ConflictWarning(
                    "unused-online-role",
                    "Маркетплейсы не используются, но им назначена роль в покупках.",
                    "high",
                )
            )
        primary = _section(retail, "retail_matrix").get("primary_online_store")
        if primary and primary != "не использует":
            warnings.append(
                ConflictWarning(
                    "unused-primary-marketplace",
                    "Указан основной маркетплейс при отсутствии покупок на них.",
                )
            )


def _number(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    match = re.match(r"^(\d+)\b", str(value))
    return int(match.group(1)) if match else None


def _validate_household(
    profile: dict[str, Any], warnings: list[ConflictWarning]
) -> None:
    person = _section(profile, "social_demographics")
    household = _section(profile, "household")
    stage = str(person.get("life_stage", ""))
    status = person.get("marital_status")
    shopper = household.get("main_shopper")
    if any(
        value is not None and not isinstance(value, str) for value in (status, shopper)
    ):
        warnings.append(
            ConflictWarning(
                "invalid-household-field",
                "Семейное положение и роль в покупках должны быть текстом.",
                "high",
            )
        )
    children = person.get("children_count")
    size = _number(household.get("household_size"))
    adults = _number(household.get("adults_count"))
    living_children = _number(household.get("children_living_together"))
    partner = household.get("partner_living_together")
    if status == "не в отношениях" and stage in {"семья с детьми", "молодая семья"}:
        warnings.append(
            ConflictWarning(
                "ambiguous-family-stage",
                "Дети могут быть у человека без партнёра. Этап жизни стоит "
                "уточнить: «родитель без партнёра с детьми».",
                "low",
            )
        )
    if (stage.startswith("пара") and status == "не в отношениях") or (
        stage == "родитель без партнёра с детьми"
        and status in ("в браке", "в отношениях")
    ):
        warnings.append(
            ConflictWarning(
                "family-stage-partner-mismatch",
                "Этап жизни не совпадает с наличием партнёра.",
                "high",
            )
        )
    parent_stages = {
        "пара с детьми",
        "родитель без партнёра с детьми",
        "родитель взрослых детей",
        "семья с детьми",
        "молодая семья",
    }
    if (
        (children == "нет детей" and stage in parent_stages)
        or ("без детей" in stage and children and children != "нет детей")
        or (stage == "родитель взрослых детей" and children != "взрослые дети")
    ):
        warnings.append(
            ConflictWarning(
                "family-stage-children-mismatch",
                "Этап жизни не совпадает с информацией о детях.",
                "high",
            )
        )
    if size is not None and size < 1:
        warnings.append(
            ConflictWarning(
                "invalid-household-size",
                "В домохозяйстве должен быть респондент.",
                "high",
            )
        )
    if adults is not None and living_children is not None:
        lower_bound = "и более" in str(household.get("household_size", ""))
        if (
            adults < 1
            or living_children < 0
            or (
                size is not None
                and (
                    adults + living_children < size
                    if lower_bound
                    else adults + living_children != size
                )
            )
        ):
            warnings.append(
                ConflictWarning(
                    "household-composition-mismatch",
                    "Число взрослых и проживающих детей не совпадает с размером семьи.",
                    "high",
                )
            )
    if partner is True and (adults is not None and adults < 2):
        warnings.append(
            ConflictWarning(
                "partner-household-mismatch",
                "Совместное проживание с партнёром требует как минимум двух взрослых.",
                "high",
            )
        )
    if partner is True and status == "не в отношениях":
        warnings.append(
            ConflictWarning(
                "partner-status-mismatch",
                "Указано проживание с партнёром при статусе «не в отношениях».",
                "high",
            )
        )
    if size == 1 and shopper in (
        "совместно",
        "другой член семьи",
    ):
        warnings.append(
            ConflictWarning(
                "single-household-shopper",
                "У живущего одного респондента покупки назначены другому члену семьи.",
                "high",
            )
        )


def _validate_profession(work: dict[str, Any], warnings: list[ConflictWarning]) -> None:
    profession = work.get("profession")
    work_format = work.get("work_format")
    options = WORK_FORMATS.get(str(profession))
    # Legacy "office" is also used to mean physical presence at work.
    compatible = work_format == "офис" and options and "на месте работы" in options
    if options and work_format and work_format not in options and not compatible:
        warnings.append(
            ConflictWarning(
                "profession-work-format",
                "Формат работы не соответствует типовой модели профессии; "
                "нужно уточнить обязанности или формат.",
            )
        )
    schedules = WORK_SCHEDULES.get(str(profession))
    schedule = work.get("work_schedule")
    if schedules and schedule and schedule not in schedules:
        warnings.append(
            ConflictWarning(
                "profession-work-schedule",
                "График выходит за рамки типовой модели профессии; "
                "требуется уточнение.",
            )
        )
    if work.get("employment") == "пенсия" and profession == "студент":
        warnings.append(
            ConflictWarning(
                "employment-profession-mismatch",
                "Профессия и основной статус занятости требуют уточнения.",
            )
        )
