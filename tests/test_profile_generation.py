from app.rules.causal_validation import validate_profile
from app.rules.geography import CITY_PROFILES
from app.rules.profile_generation import generate_profiles
from app.rules.profile_quality import assess_profile_quality


def test_generated_profiles_are_complete_and_consistent() -> None:
    profiles = generate_profiles(1_000, seed=42)

    audit = assess_profile_quality(profiles)

    assert audit["status"] == "pass"
    assert audit["missing_fields"] == {}
    assert audit["causal_conflicts"] == {}
    assert all(not validate_profile(profile) for profile in profiles)


def test_generation_is_deterministic_for_a_seed() -> None:
    assert generate_profiles(12, seed=7) == generate_profiles(12, seed=7)


def test_geography_and_retail_channels_stay_connected() -> None:
    profiles = generate_profiles(1_000, seed=3)
    known_cities = {city.city for city in CITY_PROFILES}

    generated_cities = {
        profile["social_demographics"]["residence_region"] for profile in profiles
    }
    assert generated_cities <= known_cities
    for profile in profiles:
        retail = profile["retail_profile"]
        channels = retail["channel_usage"]
        assert (
            retail["retail_matrix"]["primary_offline_store"]
            in retail["available_offline_networks"]
        )
        if not retail["quick_commerce_available"]:
            assert channels["быстрая доставка"] == "не использует"
        if not retail["store_delivery_available"]:
            assert channels["доставка из магазинов"] == "не использует"


def test_work_context_prevents_impossible_combinations() -> None:
    profiles = generate_profiles(1_000, seed=11)
    for profile in profiles:
        person = profile["social_demographics"]
        work = profile["socioeconomics"]
        if work["profession"] == "пенсионер":
            assert person["age"] >= 55
        if work["employment"] in {"учится", "пенсия", "временно не работает"}:
            assert work["work_format"] == "не работает"
            assert work["work_schedule"] == "нет рабочего графика"
        if work["work_format"] == "удалённо":
            assert work["commute_time"] == "не ездит на работу"
        if work["work_format"] == "разъездная работа":
            assert work["commute_time"] == "в пути большую часть рабочего дня"


def test_validator_reports_an_impossible_work_context() -> None:
    profile = generate_profiles(1, seed=1)[0]
    profile["socioeconomics"].update(
        {
            "employment": "пенсия",
            "profession": "пенсионер",
            "work_format": "офис",
            "work_schedule": "5/2",
            "commute_time": "30–60 минут",
        }
    )

    assert {warning.code for warning in validate_profile(profile)} >= {
        "non-working-work-context"
    }

