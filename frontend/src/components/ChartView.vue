<script setup>
import { computed, ref, watch } from "vue";
import { apiClient } from "../api/client";

const props = defineProps({ interviewId: String, run: Object, quality: Object });
const analytics = ref(null);
const filters = ref({});
const filterField = ref("city");
const filterValue = ref("");
const crossField = ref("age_group");
const compareField = ref("work_format");
const chartType = ref("bars");
const labels = { city: "Город", age_group: "Возраст", employment: "Занятость", work_format: "Формат работы", work_schedule: "График", buyer_type: "Тип покупателя", price_sensitivity: "Цена", purchase_format: "Покупки" };
const points = computed(() => analytics.value?.points || []);
const n = computed(() => analytics.value?.selected_respondents || 0);
const max = computed(() => Math.max(1, ...points.value.map((point) => point.count)));
const options = computed(() => analytics.value?.filter_options || {});
const percent = (count, total = n.value) => total ? (count * 100 / total).toFixed(1) : "0.0";

async function load() {
  if (!props.interviewId || !props.run?.id) return;
  analytics.value = await apiClient.getAnalytics(props.interviewId, props.run.id, { filters: filters.value, cross_tab_field: crossField.value, compare_field: compareField.value });
}
function addFilter() {
  if (!filterValue.value) return;
  filters.value = { ...filters.value, [filterField.value]: [filterValue.value] };
  filterValue.value = "";
}
function clearFilters() { filters.value = {}; load(); }
watch(() => props.run?.id, () => { filters.value = {}; load(); }, { immediate: true });
</script>

<template>
  <section class="panel analytics">
    <div class="panel-heading"><div><p class="eyebrow">Аналитика</p><h2>{{ run?.analysis?.chart?.title || "Аналитика" }}</h2></div><span v-if="analytics" class="count">{{ n }}</span></div>
    <div v-if="run && analytics" class="analytics-content">
      <div class="analytics-controls"><select v-model="filterField"><option v-for="(label, field) in labels" :key="field" :value="field">{{ label }}</option></select><select v-model="filterValue"><option value="">Значение…</option><option v-for="value in options[filterField] || []" :key="value">{{ value }}</option></select><button class="small-button" @click="addFilter">Добавить</button><button class="small-button primary-small" @click="load">Применить</button><button class="small-button" @click="clearFilters">Сбросить</button></div>
      <p class="analytics-note">n = {{ n }} из {{ analytics.total_respondents }}. Проценты — от выбранных респондентов.</p>
      <p v-if="run.provenance?.uncategorized_respondents" class="analytics-note">Без категорий: {{ run.provenance.uncategorized_respondents }} ответов во всём пуле. Они сгруппированы по началу текста.</p>
      <div class="chart-switch"><button :class="{ selected: chartType === 'bars' }" @click="chartType = 'bars'">Столбцы</button><button :class="{ selected: chartType === 'table' }" @click="chartType = 'table'">Таблица</button></div>
      <div v-if="chartType === 'bars'" class="bars"><div v-for="point in points" :key="point.label" class="bar-row"><div class="bar-label"><span>{{ point.label }}</span><strong>{{ point.count }} · {{ percent(point.count) }}%</strong></div><div class="track"><i :style="{ width: `${point.count / max * 100}%` }" /></div></div></div>
      <table v-else class="cross-table"><tbody><tr v-for="point in points" :key="point.label"><th>{{ point.label }}</th><td>{{ point.count }}</td><td>{{ percent(point.count) }}%</td></tr></tbody></table>
      <section class="analytic-section"><h3>Кросс-таблица</h3><select v-model="crossField"><option v-for="(label, field) in labels" :key="field" :value="field">{{ label }}</option></select><button class="small-button" @click="load">Обновить</button><table v-if="analytics.cross_table?.rows?.length" class="cross-table"><thead><tr><th>Категория</th><th v-for="(column, i) in analytics.cross_table.columns" :key="column">{{ column }} <small>n={{ analytics.cross_table.column_totals[i] }}</small></th></tr></thead><tbody><tr v-for="row in analytics.cross_table.rows" :key="row.label"><th>{{ row.label }}</th><td v-for="(count, i) in row.counts" :key="i">{{ count }} <small>{{ percent(count, analytics.cross_table.column_totals[i]) }}%</small></td></tr></tbody></table></section>
      <section class="analytic-section"><h3>Сравнение сегментов</h3><select v-model="compareField"><option v-for="(label, field) in labels" :key="field" :value="field">{{ label }}</option></select><button class="small-button" @click="load">Обновить</button><article v-for="segment in analytics.comparison?.segments || []" :key="segment.label" class="segment"><strong>{{ segment.label }}</strong> <small>n={{ segment.respondent_count }}</small><p v-if="segment.respondent_count < 5">Малый сегмент — интерпретируйте осторожно.</p><span v-for="(delta, label) in segment.deltas_pp" :key="label">{{ label }}: {{ delta > 0 ? '+' : '' }}{{ delta }} п.п. </span></article></section>
    </div>
    <p v-else class="muted">График появится после первого вопроса.</p>
    <div v-if="quality" class="quality-card">Качество пула: {{ quality.status === 'pass' ? 'проверено' : 'есть замечания' }} · пропуски {{ Object.keys(quality.missing_fields).length }} · конфликты {{ Object.keys(quality.causal_conflicts).length }}</div>
  </section>
</template>
