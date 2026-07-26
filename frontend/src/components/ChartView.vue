<script setup>
import { computed } from "vue";

const props = defineProps({ chart: { type: Object, default: null } });
const maximum = computed(() => Math.max(1, ...(props.chart?.points || []).map((p) => p.value)));
</script>

<template>
  <section class="panel analytics">
    <div class="panel-heading">
      <div>
        <p class="eyebrow">Синтез</p>
        <h2>{{ chart?.title || "Аналитика" }}</h2>
      </div>
    </div>
    <div v-if="chart?.points?.length" class="bars">
      <div
        v-for="point in chart.points"
        :key="`${point.respondent_id}:${point.label}`"
        class="bar-row"
      >
        <div class="bar-label"><span>{{ point.label }}</span><strong>{{ point.value }}</strong></div>
        <div class="track"><i :style="{ width: `${(point.value / maximum) * 100}%` }" /></div>
      </div>
    </div>
    <p v-else class="muted">График появится после первого вопроса.</p>
  </section>
</template>
