"""Detect contradictions that make a synthetic profile unreliable."""

from dataclasses import dataclass
from typing import Any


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
    if not isinstance(age, int) or not 18 <= age <= 100:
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


def _validate_digital(profile: dict[str, Any], warnings: list[ConflictWarning]) -> None:
    literacy = str(
        _section(profile, "psychographics").get("digital_literacy", "")
    ).lower()
    marketplace = str(
        _section(profile, "media_profile").get("marketplace_usage", "")
    ).lower()
    frequent = {"ежедневно", "несколько раз в неделю", "еженедельно"}
    if literacy == "низкая" and marketplace in frequent:
        warnings.append(
            ConflictWarning(
                "digital-marketplace",
                "Низкая цифровая грамотность конфликтует с частым "
                "использованием маркетплейсов.",
                "medium",
            )
        )
