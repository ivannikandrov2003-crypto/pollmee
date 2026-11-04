"""Generate internally consistent, research-ready synthetic respondents."""

from random import Random
from typing import Any

from app.rules.geography import choose_city


def generate_profiles(count: int, *, seed: int | None = None) -> list[dict[str, Any]]:
    if not 1 <= count <= 1000:
        raise ValueError("respondent_count must be between 1 and 1000")
    random = Random(seed)
    return [_generate_profile(index, random) for index in range(1, count + 1)]


def _generate_profile(index: int, random: Random) -> dict[str, Any]:
    age = _choose_age(random)
    city = choose_city(random)
    life_stage, marital_status, children_count = _household_stage(age, random)
    work = _work_context(age, random)
    income = _income(work["employment"], city.regional_cluster, random)
    buyer_type = _buyer_type(income, random)
    price_sensitivity = _price_sensitivity(income, buyer_type, random)
    literacy = _digital_literacy(age, random)
    channels = _channel_usage(
        city.quick_commerce_available, city.store_delivery_available, literacy, random
    )
    return {
        "respondent_id": f"respondent_{index:03d}",
        "social_demographics": {
            "gender": random.choice(("мужчина", "женщина")),
            "age": age,
            "age_group": _age_group(age),
            "life_stage": life_stage,
            "residence_region": city.city,
            "federal_district": city.federal_district,
            "regional_cluster": city.regional_cluster,
            "settlement_type": city.settlement_type,
            "marital_status": marital_status,
            "children_count": children_count,
        },
        "household": {
            "household_size": _household_size(children_count, marital_status, random),
            "main_shopper": random.choice(
                ("сам респондент", "совместно", "другой член семьи")
            ),
        },
        "socioeconomics": {
            **work,
            "education": _education(age, work["employment"], random),
            "personal_income": income,
            "material_position": _material_position(income),
        },
        "consumer_style": {
            "buyer_type": buyer_type,
            "brand_switching_frequency": _brand_switching(buyer_type, random),
        },
        "psychographics": {
            "price_sensitivity": price_sensitivity,
            "discount_sensitivity": _discount_sensitivity(
                buyer_type, price_sensitivity
            ),
            "brand_loyalty": _brand_loyalty(buyer_type),
            "digital_literacy": literacy,
        },
        "media_profile": {
            "marketplace_usage": _marketplace_usage(literacy, age, random),
            "telegram_usage": _social_usage(age, random),
            "review_reading": random.choice(
                ("всегда перед покупкой", "иногда", "редко")
            ),
        },
        "retail_profile": {
            "main_purchase_format": _purchase_format(channels, random),
            "available_offline_networks": list(city.offline_networks),
            "available_online_channels": [
                "Ozon",
                "Wildberries",
                "Яндекс Маркет",
            ],
            "quick_commerce_available": city.quick_commerce_available,
            "store_delivery_available": city.store_delivery_available,
            "channel_usage": channels,
            "online_purchase_frequency": channels["маркетплейсы"],
            "fmcg_online_penetration": any(
                channels[name] != "не использует"
                for name in ("быстрая доставка", "доставка из магазинов")
            ),
            "shopping_context": _shopping_context(channels, random),
            "retail_matrix": {
                "primary_offline_store": random.choice(city.offline_networks),
                "primary_online_store": random.choice(
                    ("Ozon", "Wildberries", "Яндекс Маркет")
                ),
            },
        },
        "behavioral_triggers": {
            "event_response_profile": _event_responses(price_sensitivity, buyer_type)
        },
        "category_behavior": _category_behavior(price_sensitivity, buyer_type, random),
    }


def _choose_age(random: Random) -> int:
    low, high = random.choices(
        ((18, 24), (25, 34), (35, 44), (45, 59), (60, 75)),
        weights=(15, 23, 21, 24, 17),
        k=1,
    )[0]
    return random.randint(low, high)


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


def _household_stage(age: int, random: Random) -> tuple[str, str, str]:
    if age <= 24:
        return (
            "начало самостоятельной жизни",
            random.choice(("не в отношениях", "в отношениях")),
            "нет детей",
        )
    if age <= 34:
        children = random.choices(
            ("нет детей", "1 ребёнок", "2 детей"), (52, 36, 12), k=1
        )[0]
        stage = (
            "молодая семья" if children != "нет детей" else "самостоятельный взрослый"
        )
        return (
            stage,
            random.choice(("в браке", "в отношениях", "не в отношениях")),
            children,
        )
    if age <= 59:
        children = random.choices(
            ("нет детей", "1 ребёнок", "2 детей", "3 и более"), (20, 35, 35, 10), k=1
        )[0]
        stage = "семья с детьми" if children != "нет детей" else "взрослый без детей"
        return stage, random.choice(("в браке", "не в отношениях")), children
    return (
        "старший возраст",
        random.choice(("в браке", "не в отношениях")),
        random.choice(("взрослые дети", "нет детей")),
    )


def _work_context(age: int, random: Random) -> dict[str, str]:
    if age <= 22 and random.random() < 0.58:
        return _not_working("учится", "студент")
    if age >= 65 and random.random() < 0.7:
        return _not_working("пенсия", "пенсионер")
    employment = random.choices(
        (
            "полная занятость",
            "частичная занятость",
            "самозанятый/ИП",
            "временно не работает",
        ),
        (61, 13, 16, 10),
        k=1,
    )[0]
    if employment == "временно не работает":
        return _not_working(employment, "не работает")
    if employment == "самозанятый/ИП":
        work_format = random.choice(("удалённо", "гибрид", "разъездная работа"))
        return {
            "employment": employment,
            "profession": random.choice(
                ("самозанятый", "индивидуальный предприниматель", "фрилансер")
            ),
            "work_format": work_format,
            "work_schedule": "гибкий график",
            "commute_time": "в пути большую часть рабочего дня"
            if work_format == "разъездная работа"
            else "не ездит на работу"
            if work_format == "удалённо"
            else random.choice(("до 30 минут", "30–60 минут")),
        }
    work_format = random.choices(
        ("офис", "гибрид", "удалённо", "разъездная работа"), (45, 25, 22, 8), k=1
    )[0]
    commute = (
        "в пути большую часть рабочего дня"
        if work_format == "разъездная работа"
        else "не ездит на работу"
        if work_format == "удалённо"
        else random.choice(("до 30 минут", "30–60 минут", "более часа"))
    )
    return {
        "employment": employment,
        "profession": random.choice(
            (
                "специалист",
                "руководитель",
                "работник торговли",
                "рабочий",
                "учитель",
                "медицинский работник",
                "инженер",
                "водитель",
            )
        ),
        "work_format": work_format,
        "work_schedule": random.choices(
            ("5/2", "2/2", "сменный график", "гибкий график"), (56, 20, 14, 10), k=1
        )[0],
        "commute_time": commute,
    }


def _not_working(employment: str, profession: str) -> dict[str, str]:
    return {
        "employment": employment,
        "profession": profession,
        "work_format": "не работает",
        "work_schedule": "нет рабочего графика",
        "commute_time": "не ездит на работу",
    }


def _income(employment: str, cluster: str, random: Random) -> str:
    if employment in {"пенсия", "учится", "временно не работает"}:
        return random.choices(
            ("до 30 тыс. ₽", "30–50 тыс. ₽", "50–80 тыс. ₽"), (46, 44, 10), k=1
        )[0]
    options = (
        "до 50 тыс. ₽",
        "50–80 тыс. ₽",
        "80–120 тыс. ₽",
        "120–200 тыс. ₽",
        "свыше 200 тыс. ₽",
    )
    weights = (
        (14, 34, 30, 17, 5) if cluster != "столичные рынки" else (6, 20, 31, 29, 14)
    )
    return random.choices(options, weights, k=1)[0]


def _buyer_type(income: str, random: Random) -> str:
    if "свыше" in income or "120–200" in income:
        return random.choices(
            ("прагматик", "бренд-ориентированный", "премиум-покупатель", "новатор"),
            (35, 30, 20, 15),
            k=1,
        )[0]
    return random.choices(
        ("охотник за скидками", "прагматик", "привычный покупатель", "новатор"),
        (34, 37, 20, 9),
        k=1,
    )[0]


def _price_sensitivity(income: str, buyer_type: str, random: Random) -> str:
    if buyer_type == "премиум-покупатель":
        return random.choice(("низкая", "средняя"))
    if "до 30" in income or "до 50" in income or buyer_type == "охотник за скидками":
        return random.choices(("высокая", "средняя"), (76, 24), k=1)[0]
    return random.choices(("высокая", "средняя", "низкая"), (29, 54, 17), k=1)[0]


def _digital_literacy(age: int, random: Random) -> str:
    if age >= 60:
        return random.choices(("низкая", "средняя", "высокая"), (28, 54, 18), k=1)[0]
    return random.choices(("низкая", "средняя", "высокая"), (7, 52, 41), k=1)[0]


def _channel_usage(
    quick: bool, delivery: bool, literacy: str, random: Random
) -> dict[str, str]:
    online = (
        "не использует"
        if literacy == "низкая" and random.random() < 0.6
        else random.choice(("раз в месяц", "несколько раз в месяц", "еженедельно"))
    )
    return {
        "магазины у дома": random.choice(("несколько раз в неделю", "еженедельно")),
        "маркетплейсы": online,
        "быстрая доставка": random.choice(
            ("не использует", "раз в месяц", "несколько раз в месяц")
        )
        if quick
        else "не использует",
        "доставка из магазинов": random.choice(
            ("не использует", "раз в месяц", "несколько раз в месяц")
        )
        if delivery
        else "не использует",
    }


def _purchase_format(channels: dict[str, str], random: Random) -> str:
    if channels["быстрая доставка"] != "не использует" and random.random() < 0.25:
        return "смешанный: офлайн и доставка"
    return random.choice(
        (
            "магазин у дома",
            "гипермаркет и крупные закупки",
            "смешанный: офлайн и онлайн",
        )
    )


def _event_responses(price: str, buyer_type: str) -> dict[str, str]:
    price_increase = (
        "перейдёт на более доступный аналог"
        if price == "высокая"
        else "сравнит альтернативы"
        if price == "средняя"
        else "скорее сохранит привычный выбор"
    )
    discount = (
        "активно воспользуется скидкой"
        if buyer_type == "охотник за скидками" or price == "высокая"
        else "рассмотрит скидку, если товар нужен"
    )
    return {
        "price_increase": price_increase,
        "discount": discount,
        "out_of_stock": "выберет привычный аналог",
        "changed_composition": "проверит состав перед повторной покупкой",
        "trusted_recommendation": "прислушается и сравнит с привычным вариантом",
    }


def _shopping_context(channels: dict[str, str], random: Random) -> dict[str, str]:
    return {
        "shopping_mission": random.choice(
            ("повседневная покупка", "еженедельная закупка", "крупная закупка")
        ),
        "planning_style": random.choice(
            ("ходит со списком", "частично планирует", "решает в магазине")
        ),
        "online_role": (
            "использует для регулярных покупок"
            if channels["маркетплейсы"] in {"еженедельно", "несколько раз в месяц"}
            else "использует эпизодически"
        ),
    }


def _category_behavior(
    price: str, buyer_type: str, random: Random
) -> dict[str, dict[str, str]]:
    dairy_brand = (
        "проверенная марка"
        if buyer_type == "бренд-ориентированный"
        else "выбирает по цене и составу"
    )
    return {
        "молочные продукты": {
            "purchase_frequency": random.choice(
                ("ежедневно", "несколько раз в неделю", "раз в неделю")
            ),
            "average_spend": random.choice(
                ("до 500 ₽", "500–1 000 ₽", "1 000–1 500 ₽")
            ),
            "choice_driver": "цена" if price == "высокая" else "состав и вкус",
            "main_brand": dairy_brand,
        },
        "готовая еда": {
            "purchase_frequency": random.choice(
                ("несколько раз в неделю", "раз в неделю", "реже раза в месяц")
            ),
            "average_spend": random.choice(
                ("до 500 ₽", "500–1 000 ₽", "1 000–1 500 ₽")
            ),
            "choice_driver": "удобство"
            if buyer_type == "прагматик"
            else "цена и состав",
            "main_brand": "выбирает по ситуации",
        },
        "товары для дома": {
            "purchase_frequency": random.choice(
                ("раз в месяц", "раз в 2–3 месяца", "по необходимости")
            ),
            "average_spend": random.choice(
                ("до 1 000 ₽", "1 000–2 000 ₽", "2 000–3 000 ₽")
            ),
            "choice_driver": "скидка"
            if price == "высокая"
            else "качество и привычная марка",
            "main_brand": "есть несколько привычных вариантов",
        },
    }


def _household_size(children: str, status: str, random: Random) -> str:
    if children == "нет детей":
        return (
            "1 человек"
            if status == "не в отношениях"
            else random.choice(("2 человека", "3 человека"))
        )
    if children == "1 ребёнок":
        return random.choice(("3 человека", "4 человека"))
    if children == "2 детей":
        return "4 человека"
    if children == "3 и более":
        return random.choice(("5 человек", "6 и более"))
    return random.choice(("1 человек", "2 человека"))


def _education(age: int, employment: str, random: Random) -> str:
    if employment == "учится":
        return "незаконченное высшее"
    if age <= 24:
        return random.choice(("среднее специальное", "незаконченное высшее", "высшее"))
    return random.choices(
        ("среднее", "среднее специальное", "высшее"), (15, 35, 50), k=1
    )[0]


def _material_position(income: str) -> str:
    if "до 30" in income or "до 50" in income:
        return "хватает на еду и одежду, крупные покупки планирует"
    if "свыше" in income or "120–200" in income:
        return "денег достаточно для большинства покупок"
    return "хватает на повседневные расходы, крупные покупки планирует"


def _brand_switching(buyer_type: str, random: Random) -> str:
    if buyer_type == "охотник за скидками":
        return random.choice(("часто", "иногда"))
    if buyer_type == "бренд-ориентированный":
        return random.choice(("редко", "никогда"))
    return random.choice(("иногда", "редко"))


def _discount_sensitivity(buyer_type: str, price: str) -> str:
    return (
        "высокая"
        if buyer_type == "охотник за скидками" or price == "высокая"
        else "средняя"
    )


def _brand_loyalty(buyer_type: str) -> str:
    if buyer_type == "бренд-ориентированный":
        return "высокая"
    if buyer_type in {"новатор", "охотник за скидками"}:
        return "низкая"
    return "средняя"


def _marketplace_usage(literacy: str, age: int, random: Random) -> str:
    if literacy == "низкая":
        return random.choice(("не использует", "реже раза в месяц"))
    if age >= 60:
        return random.choice(("реже раза в месяц", "раз в месяц", "еженедельно"))
    return random.choice(("раз в месяц", "несколько раз в месяц", "еженедельно"))


def _social_usage(age: int, random: Random) -> str:
    if age >= 60:
        return random.choice(("редко", "несколько раз в неделю", "ежедневно"))
    return random.choice(("несколько раз в неделю", "ежедневно"))
