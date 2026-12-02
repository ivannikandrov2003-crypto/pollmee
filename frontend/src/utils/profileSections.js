const sections = [
  ["Семья и образ жизни", [
    ["Возраст", "social_demographics.age"],
    ["Этап жизни", "social_demographics.life_stage"],
    ["Семейное положение", "social_demographics.marital_status"],
    ["Дети", "social_demographics.children_count"],
    ["Состав семьи", "household.household_size"],
    ["Взрослых в домохозяйстве", "household.adults_count"],
    ["Детей живёт вместе", "household.children_living_together"],
    ["Живёт с партнёром", "household.partner_living_together"],
    ["Кто делает покупки", "household.main_shopper"],
    ["Тип населённого пункта", "social_demographics.settlement_type"],
    ["Федеральный округ", "social_demographics.federal_district"],
  ]],
  ["Работа и доход", [
    ["Занятость", "socioeconomics.employment"],
    ["Профессия", "socioeconomics.profession"],
    ["Формат работы", "socioeconomics.work_format"],
    ["График", "socioeconomics.work_schedule"],
    ["Дорога на работу", "socioeconomics.commute_time"],
    ["Образование", "socioeconomics.education"],
    ["Личный доход", "socioeconomics.personal_income"],
    ["Материальное положение", "socioeconomics.material_position"],
  ]],
  ["Покупательские привычки", [
    ["Тип покупателя", "consumer_style.buyer_type"],
    ["Смена брендов", "consumer_style.brand_switching_frequency"],
    ["Чувствительность к цене", "psychographics.price_sensitivity"],
    ["Чувствительность к скидкам", "psychographics.discount_sensitivity"],
    ["Лояльность брендам", "psychographics.brand_loyalty"],
    ["Цифровая грамотность", "psychographics.digital_literacy"],
  ]],
  ["Магазины и каналы покупок", [
    ["Основной формат покупок", "retail_profile.main_purchase_format"],
    ["Основной магазин", "retail_profile.retail_matrix.primary_offline_store"],
    ["Основной онлайн-магазин", "retail_profile.retail_matrix.primary_online_store"],
    ["Доступные магазины", "retail_profile.available_offline_networks"],
    ["Онлайн-площадки", "retail_profile.available_online_channels"],
    ["Быстрая доставка доступна", "retail_profile.quick_commerce_available"],
    ["Доставка из магазинов доступна", "retail_profile.store_delivery_available"],
    ["Онлайн-покупки", "retail_profile.online_purchase_frequency"],
    ["Покупательская задача", "retail_profile.shopping_context.shopping_mission"],
    ["Планирование покупок", "retail_profile.shopping_context.planning_style"],
  ]],
  ["Медиа и отзывы", [
    ["Маркетплейсы", "media_profile.marketplace_usage"],
    ["Telegram", "media_profile.telegram_usage"],
    ["Чтение отзывов", "media_profile.review_reading"],
  ]],
  ["Реакция на изменения", [
    ["Повышение цены", "behavioral_triggers.event_response_profile.price_increase"],
    ["Скидки", "behavioral_triggers.event_response_profile.discount"],
    ["Нет привычного товара", "behavioral_triggers.event_response_profile.out_of_stock"],
    ["Изменение состава", "behavioral_triggers.event_response_profile.changed_composition"],
    ["Рекомендация знакомых", "behavioral_triggers.event_response_profile.trusted_recommendation"],
  ]],
];

function display(value) {
  if (value === true) return "Да";
  if (value === false) return "Нет";
  if (Array.isArray(value)) return value.map(display).filter(Boolean).join(", ");
  if (value == null || value === "" || value === "-" || typeof value === "object") return "";
  return String(value);
}

export function profileValue(profile, path) {
  return display(path.split(".").reduce((value, key) => value?.[key], profile));
}

export function profileSections(profile = {}) {
  const result = sections.map(([title, fields]) => ({
    title,
    rows: fields.map(([label, path]) => ({ label, value: profileValue(profile, path) })).filter((row) => row.value),
  })).filter((section) => section.rows.length);
  const channels = profile.retail_profile?.channel_usage;
  if (channels && typeof channels === "object") {
    const rows = Object.entries(channels).map(([label, value]) => ({ label, value: display(value) })).filter((row) => row.value);
    if (rows.length) result.push({ title: "Частота покупок по каналам", rows });
  }
  const categoryLabels = { yogurt: "Йогурты" };
  const categoryFields = { purchase_frequency: "Частота покупки", average_spend: "Расходы", choice_driver: "Критерий выбора", main_brand: "Основной бренд", preferred_brand: "Предпочитаемый бренд" };
  for (const [category, values] of Object.entries(profile.category_behavior || {})) {
    if (!values || typeof values !== "object") continue;
    const rows = Object.entries(categoryFields).map(([key, label]) => ({ label, value: display(values[key]) })).filter((row) => row.value);
    if (rows.length) result.push({ title: `Покупки: ${categoryLabels[category] || category.replaceAll("_", " ")}`, rows });
  }
  return result;
}
