from typing import Any

import pytest

from app.rules.causal_validation import validate_profile
from app.rules.profile_generation import generate_profiles


def test_family_and_household_relationships_across_seeds() -> None:
    single_parents = 0
    for seed in range(10):
        for profile in generate_profiles(300, seed=seed):
            person = profile["social_demographics"]
            household = profile["household"]
            adults = household["adults_count"]
            children = household["children_living_together"]
            size = int(household["household_size"].split()[0])
            assert size == adults + children
            assert adults >= 1
            if household["partner_living_together"]:
                assert adults >= 2
                assert person["marital_status"] != "не в отношениях"
            if adults == 1:
                assert household["main_shopper"] == "сам респондент"
            if person["life_stage"] == "родитель без партнёра с детьми":
                single_parents += 1
                assert person["marital_status"] == "не в отношениях"
                assert children > 0
            assert not validate_profile(profile)
    assert single_parents > 0


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        (
            {
                "social_demographics": {
                    "life_stage": "пара с детьми",
                    "marital_status": "не в отношениях",
                }
            },
            "family-stage-partner-mismatch",
        ),
        (
            {
                "social_demographics": {
                    "life_stage": "пара с детьми",
                    "children_count": "нет детей",
                }
            },
            "family-stage-children-mismatch",
        ),
        (
            {
                "household": {
                    "adults_count": 1,
                    "children_living_together": 2,
                    "household_size": "2 человека",
                }
            },
            "household-composition-mismatch",
        ),
        (
            {
                "household": {
                    "adults_count": 1,
                    "children_living_together": 0,
                    "household_size": "1 человек",
                    "main_shopper": "другой член семьи",
                }
            },
            "single-household-shopper",
        ),
        (
            {
                "socioeconomics": {
                    "profession": "водитель",
                    "work_format": "удалённо",
                }
            },
            "profession-work-format",
        ),
        (
            {
                "media_profile": {"marketplace_usage": "ежедневно"},
                "retail_profile": {"online_purchase_frequency": "не использует"},
            },
            "marketplace-frequency-mismatch",
        ),
        (
            {
                "retail_profile": {
                    "main_purchase_format": "смешанный: офлайн и онлайн",
                    "channel_usage": {
                        "маркетплейсы": "не использует",
                        "быстрая доставка": "не использует",
                        "доставка из магазинов": "не использует",
                    },
                }
            },
            "purchase-format-online",
        ),
        (
            {
                "retail_profile": {
                    "main_purchase_format": "смешанный: офлайн и доставка",
                    "channel_usage": {
                        "быстрая доставка": "не использует",
                        "доставка из магазинов": "не использует",
                    },
                }
            },
            "purchase-format-delivery",
        ),
    ],
)
def test_validator_detects_independently_introduced_conflicts(
    changes: dict[str, dict[str, Any]],
    expected: str,
) -> None:
    profile = generate_profiles(1, seed=42)[0]
    for section, values in changes.items():
        profile[section].update(values)
    assert expected in {warning.code for warning in validate_profile(profile)}


def test_single_parent_is_valid_and_not_forced_into_a_relationship() -> None:
    profile = generate_profiles(1, seed=42)[0]
    profile["social_demographics"].update(
        {
            "life_stage": "родитель без партнёра с детьми",
            "marital_status": "не в отношениях",
            "children_count": "1 ребёнок",
        }
    )
    profile["household"].update(
        {
            "adults_count": 1,
            "children_living_together": 1,
            "partner_living_together": False,
            "household_size": "2 человека",
            "main_shopper": "сам респондент",
        }
    )
    assert not validate_profile(profile)


def test_low_digital_literacy_does_not_prohibit_regular_online_purchases() -> None:
    profile = generate_profiles(1, seed=42)[0]
    profile["psychographics"]["digital_literacy"] = "низкая"
    profile["media_profile"]["marketplace_usage"] = "еженедельно"
    profile["retail_profile"]["online_purchase_frequency"] = "еженедельно"
    profile["retail_profile"]["channel_usage"]["маркетплейсы"] = "еженедельно"
    assert not validate_profile(profile)


def test_legacy_family_label_is_an_ambiguity_not_an_impossible_single_parent() -> None:
    profile = generate_profiles(1, seed=42)[0]
    profile["social_demographics"].update(
        {
            "life_stage": "семья с детьми",
            "marital_status": "не в отношениях",
            "children_count": "1 ребёнок",
        }
    )
    profile["household"]["partner_living_together"] = False
    warnings = validate_profile(profile)
    ambiguity = next(w for w in warnings if w.code == "ambiguous-family-stage")
    assert ambiguity.risk_level == "low"
    assert not any(w.code == "family-stage-partner-mismatch" for w in warnings)


def test_marketplace_fields_are_one_fact_and_unused_channels_have_no_role() -> None:
    non_users = 0
    for profile in generate_profiles(1000, seed=8):
        retail = profile["retail_profile"]
        usage = retail["channel_usage"]["маркетплейсы"]
        assert profile["media_profile"]["marketplace_usage"] == usage
        assert retail["online_purchase_frequency"] == usage
        if usage == "не использует":
            non_users += 1
            assert retail["retail_matrix"]["primary_online_store"] == "не использует"
            assert retail["shopping_context"]["online_role"] == "не использует"
    assert non_users > 0
