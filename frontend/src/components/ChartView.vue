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
const crossTable = computed(() => analytics.value?.cross_table);
const segments = computed(() => analytics.value?.comparison?.segments || []);
const dimensions = computed(() => props.run.categorization_plan?.dimensions || []);
const numberFormat = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 1 });
const formatNumber = (value) => numberFormat.format(value || 0);
const formatDelta = (value) => `${value > 0 ? "+" : ""}${formatNumber(value)} п.п.`;
const n = computed(() => analytics.value?.selected_respondents || 0);
const max = computed(() => Math.max(1, ...points.value.map((point) => point.count)));
const options = computed(() => analytics.value?.filter_options || {});
const appliedFilters = computed(() => Object.entries(analytics.value?.filters || {}));
const percent = (count, total = n.value) => formatNumber(total ? count * 100 / total : 0);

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
        <p class="analytics-note">Выбрано {{ n }} из {{ analytics.total_respondents }} респондентов.</p>
        <p v-if="appliedFilters.length > 1" class="analytics-note">Между разными полями применяется пересечение условий.</p>
        <p v-if="n > 0 && n < 5" class="analytics-note segment-warning">Маленькая подвыборка: интерпретируйте результаты осторожно.</p>
        <p v-if="run.provenance?.uncategorized_respondents" class="analytics-note">Без категорий во всём пуле: {{ run.provenance.uncategorized_respondents }}. Такие ответы сгруппированы по началу текста.</p>
        <p v-if="dimensions.length > 1 || dimensions.some((dimension) => dimension.mode === 'multi')" class="analytics-note">В одном ответе может быть несколько категорий, поэтому сумма процентов может превышать 100%.</p>
        <div class="analytics-tabs" role="group" aria-label="Вид аналитики">
          <button v-for="(label, key) in views" :key="key" :aria-pressed="view === key" :class="{ selected: view === key }" @click="view = key">{{ label }}</button>
        </div>
        <p v-if="!n" class="analytics-empty">Нет респондентов с такими условиями. Измените или сбросьте фильтры.</p>
        <template v-else-if="view === 'distribution'">
          <p v-if="chartType === 'bars' || chartType === 'table'" class="analytics-note">Доля от всех респондентов выбранной аудитории.</p>
          <div class="chart-switch" role="group" aria-label="Представление распределения"><button v-for="(label, type) in chartTypes" :key="type" :aria-pressed="chartType === type" :class="{ selected: chartType === type }" @click="chartType = type">{{ label }}</button></div>
          <div v-if="chartType === 'bars'" class="bars"><div v-for="point in points" :key="point.label" class="bar-row"><div class="bar-label"><span>{{ point.label }}</span><strong>{{ point.count }} · {{ percent(point.count) }}%</strong></div><div class="track"><i :style="{ width: `${point.count / max * 100}%` }" /></div></div></div>
          <CircularChart v-else-if="chartType === 'pie' || chartType === 'donut'" :points="points" :donut="chartType === 'donut'" />
          <div v-else class="table-scroll"><table class="cross-table"><thead><tr><th scope="col">Категория</th><th scope="col">Ответов</th><th scope="col">Доля</th></tr></thead><tbody><tr v-for="point in points" :key="point.label"><th scope="row">{{ point.label }}</th><td>{{ point.count }}</td><td>{{ percent(point.count) }}%</td></tr></tbody></table></div>
        </template>
        <section v-else-if="view === 'cross'" class="analytic-section">
          <label>
            Разбивка по
            <select v-model="crossField" aria-label="Поле кросс-таблицы" @change="load">
              <option v-for="(label, field) in labels" :key="field" :value="field">{{ label }}</option>
            </select>
          </label>
          <template v-if="crossTable?.rows.length">
            <p class="analytics-note">В ячейке указаны число респондентов и их доля внутри группы. Размер группы указан в заголовке столбца.</p>
            <div class="table-scroll" role="region" aria-label="Кросс-таблица, горизонтальная прокрутка" tabindex="0">
              <table class="cross-table grouped-table">
                <thead>
                  <tr>
                    <th scope="col">Категория</th>
                    <th v-for="(column, i) in crossTable.columns" :key="column" scope="col">
                      {{ column }}
                      <small>{{ crossTable.column_totals[i] }} чел.</small>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="row in crossTable.rows" :key="row.label">
                    <th scope="row">{{ row.label }}</th>
                    <td v-for="(count, i) in row.counts" :key="crossTable.columns[i]">
                      <strong>{{ percent(count, crossTable.column_totals[i]) }}%</strong>
                      <small>{{ count }} чел.</small>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </template>
          <p v-else class="analytics-empty">В выбранной аудитории пока нет ответов на этот вопрос.</p>
        </section>
        <section v-else class="analytic-section">
          <label>
            Сравнить по
            <select v-model="compareField" aria-label="Поле сравнения сегментов" @change="load">
              <option v-for="(label, field) in labels" :key="field" :value="field">{{ label }}</option>
            </select>
          </label>
          <template v-if="segments[0]?.categories.length">
            <p class="analytics-note">Каждый сегмент сравнивается со всей выбранной аудиторией ({{ n }} чел.).</p>
            <p v-if="segments.length === 1" class="analytics-note">В выборке один сегмент. Он совпадает со всей выбранной аудиторией, поэтому разница равна нулю.</p>
            <div class="segments-grid">
              <article v-for="segment in segments" :key="segment.label" class="segment">
                <h3>{{ segment.label }} <small>{{ segment.respondent_count }} чел.</small></h3>
                <p v-if="segment.respondent_count < 5" class="segment-warning">Малый сегмент — интерпретируйте осторожно.</p>
                <ul class="segment-categories">
                  <li v-for="category in segment.categories" :key="category.label">
                    <div class="segment-category-heading">
                      <strong>{{ category.label }}</strong>
                      <span class="segment-delta"
                        :class="{ positive: category.delta_pp > 0, negative: category.delta_pp < 0 }">
                        {{ formatDelta(category.delta_pp) }}
                      </span>
                    </div>
                    <div>{{ formatNumber(category.share_pct) }}% в сегменте · {{ formatNumber(category.baseline_pct) }}% по выборке</div>
                  </li>
                </ul>
              </article>
            </div>
          </template>
          <p v-else class="analytics-empty">В выбранной аудитории пока нет ответов на этот вопрос.</p>
        </section>
      </template>
    </div>
  </section>
</template>
