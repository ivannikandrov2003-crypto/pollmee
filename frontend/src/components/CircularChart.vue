<script setup>
import { computed, ref, watch } from "vue";
import { circularSegments } from "../utils/circularChart";

const props = defineProps({
  points: { type: Array, default: () => [] },
  donut: Boolean,
});
const segments = computed(() => circularSegments(props.points));
const total = computed(() => segments.value[0]?.total || 0);
const activeLabel = ref(null);
const active = computed(() => segments.value.find((item) => item.label === activeLabel.value));
const share = (item) => `${(item.share * 100).toFixed(1)}%`;
const description = (item) => `${item.label}: ${item.count} упоминаний, ${share(item)}`;
watch(() => props.points, () => { activeLabel.value = null; });
</script>

<template>
  <figure class="circular-chart">
    <div v-if="total" class="circular-chart-layout">
      <div class="circular-chart-visual">
        <svg viewBox="0 0 200 200" class="circular-chart-svg" role="img" :aria-label="`${donut ? 'Кольцевая' : 'Круговая'} диаграмма: ${segments.map(description).join('; ')}`">
          <g v-for="item in segments" :key="item.label" :class="{ 'slice-muted': activeLabel && activeLabel !== item.label }" @mouseenter="activeLabel = item.label" @mouseleave="activeLabel = null">
            <circle v-if="item.fullCircle" cx="100" cy="100" r="92" :fill="item.color"><title>{{ description(item) }}</title></circle>
            <path v-else :d="item.path" :fill="item.color" stroke="var(--paper)" stroke-width="1.5"><title>{{ description(item) }}</title></path>
          </g>
          <template v-if="donut">
            <circle cx="100" cy="100" r="58" fill="var(--paper)" class="donut-center" />
            <text x="100" y="98" class="donut-total">{{ total }}</text>
            <text x="100" y="116" class="donut-label">упоминаний</text>
          </template>
        </svg>
        <p class="circular-chart-value" aria-live="polite">{{ active ? description(active) : `Всего упоминаний: ${total}` }}</p>
      </div>
      <ul class="chart-legend" aria-label="Категории диаграммы">
        <li v-for="item in segments" :key="item.label">
          <button type="button" @mouseenter="activeLabel = item.label" @mouseleave="activeLabel = null" @focus="activeLabel = item.label" @blur="activeLabel = null" @click="activeLabel = activeLabel === item.label ? null : item.label">
            <span class="legend-swatch" :style="{ background: item.color }" aria-hidden="true" />
            <span class="legend-label">{{ item.label }}</span>
            <strong>{{ item.count }} · {{ share(item) }}</strong>
          </button>
        </li>
      </ul>
    </div>
    <p v-else class="analytics-empty">Нет данных для диаграммы.</p>
    <figcaption class="analytics-note">Сектора показывают доли упоминаний категорий, а не доли респондентов. В одном ответе может быть несколько категорий.</figcaption>
  </figure>
</template>
