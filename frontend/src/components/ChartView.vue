<script setup>
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { apiClient } from "../api/client";
import CircularChart from "./CircularChart.vue";

const props = defineProps({ interviewId: { type: String, required: true }, run: { type: Object, required: true } });
const analytics = ref(null);
const filters = ref({});
const filterField = ref("city");
const filterValue = ref("");
const crossField = ref("age_group");
const compareField = ref("work_format");
const view = ref("distribution");
const chartType = ref("bars");
const chartTypes = { bars: "Столбцы", pie: "Круговая", donut: "Кольцевая", table: "Таблица" };
const loading = ref(false);
const error = ref("");
let requestId = 0;
const labels = { city: "Город", age_group: "Возраст", settlement_type: "Тип населённого пункта", employment: "Занятость", profession: "Профессия", work_format: "Формат работы", work_schedule: "График", buyer_type: "Тип покупателя", price_sensitivity: "Чувствительность к цене", purchase_format: "Формат покупок" };
const views = { distribution: "Распределение", cross: "Кросс-таблица", comparison: "Сравнение сегментов" };
const points = computed(() => analytics.value?.points || []);
const n = computed(() => analytics.value?.selected_respondents || 0);
const max = computed(() => Math.max(1, ...points.value.map((point) => point.count)));
const options = computed(() => analytics.value?.filter_options || {});
const appliedFilters = computed(() => Object.entries(analytics.value?.filters || {}));
const percent = (count, total = n.value) => total ? (count * 100 / total).toFixed(1) : "0.0";

async function load() {
  const currentRequest = ++requestId;
  loading.value = true;
  error.value = "";
  try {
    const result = await apiClient.getAnalytics(props.interviewId, props.run.id, {
      filters: JSON.parse(JSON.stringify(filters.value)),
      cross_tab_field: crossField.value,
      compare_field: compareField.value,
    });
    if (currentRequest === requestId) analytics.value = result;
  } catch (caught) {
    if (currentRequest === requestId) error.value = caught instanceof Error ? caught.message : "Не удалось загрузить аналитику";
  } finally {
    if (currentRequest === requestId) loading.value = false;
  }
}
function addFilter() {
  if (!filterValue.value) return;
  const values = filters.value[filterField.value] || [];
  filters.value = { ...filters.value, [filterField.value]: [...new Set([...values, filterValue.value])] };
  filterValue.value = "";
  load();
}
function removeFilter(field) {
  const next = { ...filters.value };
  delete next[field];
  filters.value = next;
  load();
}
function clearFilters() { filters.value = {}; load(); }
watch(filterField, () => { filterValue.value = ""; });
watch([() => props.interviewId, () => props.run.id], () => {
  filters.value = {};
  analytics.value = null;
  view.value = "distribution";
  load();
}, { immediate: true });
onBeforeUnmount(() => { requestId++; });
</script>

<template>
  <section class="panel analytics" :aria-label="`Аналитика вопроса: ${run.question}`" :aria-busy="loading">
    <div class="panel-heading">
      <div><p class="eyebrow">Аналитика этого вопроса</p><h2>{{ run.analysis?.chart?.title || "Распределение ответов" }}</h2></div>
      <span v-if="analytics" class="count" aria-label="Респондентов в выборке">{{ n }}</span>
    </div>
    <div class="analytics-content">
      <form v-if="analytics" class="analytics-controls" @submit.prevent="addFilter">
        <select v-model="filterField" aria-label="Поле фильтра"><option v-for="(label, field) in labels" :key="field" :value="field">{{ label }}</option></select>
        <select v-model="filterValue" aria-label="Значение фильтра"><option value="">Выберите значение…</option><option v-for="value in options[filterField] || []" :key="value" :value="value">{{ value }}</option></select>
        <button class="small-button primary-small" :disabled="loading || !filterValue">Добавить фильтр</button>
        <button v-if="appliedFilters.length" class="small-button" type="button" :disabled="loading" @click="clearFilters">Сбросить все</button>
      </form>
      <div v-if="error" class="error" role="alert">{{ error }} <button class="small-button" type="button" :disabled="loading" @click="load">Повторить</button></div>
      <p v-if="loading" class="analytics-note" role="status">Обновляем статистику…</p>
      <template v-if="analytics && !error">
        <div v-if="appliedFilters.length" class="filter-chips">
          <button v-for="[field, values] in appliedFilters" :key="field" class="filter-chip" :disabled="loading" :aria-label="`Убрать фильтр ${labels[field]}`" @click="removeFilter(field)">{{ labels[field] }}: {{ values.join(' или ') }} ×</button>
        </div>
        <p class="analytics-note">Выбрано {{ n }} из {{ analytics.total_respondents }} респондентов. Проценты в столбцах и таблице — от выбранной аудитории.</p>
        <p v-if="appliedFilters.length > 1" class="analytics-note">Между разными полями применяется пересечение условий.</p>
        <p v-if="n > 0 && n < 5" class="analytics-note segment-warning">Маленькая подвыборка: интерпретируйте результаты осторожно.</p>
        <p v-if="run.provenance?.uncategorized_respondents" class="analytics-note">Без категорий во всём пуле: {{ run.provenance.uncategorized_respondents }}. Такие ответы сгруппированы по началу текста.</p>
        <p v-if="run.categorization_plan?.dimensions?.some((dimension) => dimension.mode === 'multi')" class="analytics-note">В одном ответе может быть несколько категорий, поэтому сумма процентов может превышать 100%.</p>
        <div class="analytics-tabs" role="group" aria-label="Вид аналитики">
          <button v-for="(label, key) in views" :key="key" :aria-pressed="view === key" :class="{ selected: view === key }" @click="view = key">{{ label }}</button>
        </div>
        <p v-if="!n" class="analytics-empty">Нет респондентов с такими условиями. Измените или сбросьте фильтры.</p>
        <template v-else-if="view === 'distribution'">
          <div class="chart-switch" role="group" aria-label="Представление распределения"><button v-for="(label, type) in chartTypes" :key="type" :aria-pressed="chartType === type" :class="{ selected: chartType === type }" @click="chartType = type">{{ label }}</button></div>
          <div v-if="chartType === 'bars'" class="bars"><div v-for="point in points" :key="point.label" class="bar-row"><div class="bar-label"><span>{{ point.label }}</span><strong>{{ point.count }} · {{ percent(point.count) }}%</strong></div><div class="track"><i :style="{ width: `${point.count / max * 100}%` }" /></div></div></div>
          <CircularChart v-else-if="chartType === 'pie' || chartType === 'donut'" :points="points" :donut="chartType === 'donut'" />
          <div v-else class="table-scroll"><table class="cross-table"><thead><tr><th scope="col">Категория</th><th scope="col">Ответов</th><th scope="col">Доля</th></tr></thead><tbody><tr v-for="point in points" :key="point.label"><th scope="row">{{ point.label }}</th><td>{{ point.count }}</td><td>{{ percent(point.count) }}%</td></tr></tbody></table></div>
        </template>
        <section v-else-if="view === 'cross'" class="analytic-section">
          <label>Разбивка по <select v-model="crossField" aria-label="Поле кросс-таблицы" @change="load"><option v-for="(label, field) in labels" :key="field" :value="field">{{ label }}</option></select></label>
          <div class="table-scroll"><table v-if="analytics.cross_table?.rows?.length" class="cross-table"><thead><tr><th scope="col">Категория</th><th v-for="(column, i) in analytics.cross_table.columns" :key="column" scope="col">{{ column }} <small>n={{ analytics.cross_table.column_totals[i] }}</small></th></tr></thead><tbody><tr v-for="row in analytics.cross_table.rows" :key="row.label"><th scope="row">{{ row.label }}</th><td v-for="(count, i) in row.counts" :key="i">{{ count }} <small>{{ percent(count, analytics.cross_table.column_totals[i]) }}%</small></td></tr></tbody></table></div>
        </section>
        <section v-else class="analytic-section">
          <label>Сравнить по <select v-model="compareField" aria-label="Поле сравнения сегментов" @change="load"><option v-for="(label, field) in labels" :key="field" :value="field">{{ label }}</option></select></label>
          <p class="analytics-note">Разница в процентных пунктах относительно всей выбранной аудитории.</p>
          <div class="segments-grid"><article v-for="segment in analytics.comparison?.segments || []" :key="segment.label" class="segment"><strong>{{ segment.label }}</strong> <small>n={{ segment.respondent_count }}</small><p v-if="segment.respondent_count < 5">Малый сегмент — интерпретируйте осторожно.</p><div v-for="(delta, label) in segment.deltas_pp" :key="label">{{ label }}: {{ delta > 0 ? '+' : '' }}{{ delta }} п.п.</div></article></div>
        </section>
      </template>
    </div>
  </section>
</template>
