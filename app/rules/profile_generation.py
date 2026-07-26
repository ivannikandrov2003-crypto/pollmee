from random import Random
from typing import Any

AGES = ("18-24", "25-35", "36-60", "60+")
REGIONS = ("Москва", "Санкт-Петербург", "Краснодарский край", "Новосибирская область")
PROFESSIONS = ("специалист", "руководитель", "учитель", "самозанятый", "пенсионер")
BUYER_TYPES = ("рациональный", "охотник за скидками", "лояльный к брендам")
STORES = ("Пятёрочка", "Магнит", "Перекрёсток", "локальные магазины")


def generate_profiles(count: int, *, seed: int | None = None) -> list[dict[str, Any]]:
    if not 1 <= count <= 1000:
        raise ValueError("respondent_count must be between 1 and 1000")
    random = Random(seed)
    profiles: list[dict[str, Any]] = []
    for index in range(1, count + 1):
        store = random.choice(STORES)
        profiles.append(
            {
                "respondent_id": f"respondent_{index:03d}",
                "social_demographics": {
                    "gender": random.choice(("мужчина", "женщина")),
                    "age_group": random.choice(AGES),
                    "residence_region": random.choice(REGIONS),
                    "settlement_type": random.choice(("крупный город", "малый город")),
                },
                "household": {"household_size": f"{random.randint(1, 5)} человека"},
                "socioeconomics": {
                    "profession": random.choice(PROFESSIONS),
                    "personal_income": random.choice(
                        ("до 50 тыс. ₽", "50–100 тыс. ₽", "100–200 тыс. ₽")
                    ),
                },
                "consumer_style": {"buyer_type": random.choice(BUYER_TYPES)},
                "psychographics": {
                    "price_sensitivity": random.choice(
                        ("низкая", "средняя", "высокая")
                    ),
                    "brand_loyalty": random.choice(("низкая", "средняя", "высокая")),
                },
                "retail_profile": {
                    "main_purchase_format": "магазин у дома",
                    "retail_matrix": {"primary_offline_store": store},
                },
                "category_behavior": {},
            }
        )
    return profiles
