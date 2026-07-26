<script setup>
defineProps({ respondents: { type: Array, default: () => [] } });
</script>

<template>
  <aside class="panel respondent-pool">
    <div class="panel-heading">
      <div>
        <p class="eyebrow">Поле исследования</p>
        <h2>Респонденты</h2>
      </div>
      <span class="count">{{ respondents.length }}</span>
    </div>
    <div class="respondent-list">
      <article v-for="item in respondents" :key="item.id" class="respondent-card">
        <span class="avatar">{{ item.label.slice(-2) }}</span>
        <div>
          <strong>{{ item.label }}</strong>
          <p>{{ item.gender }}, {{ item.age_group }}</p>
          <small>{{ item.region }} · {{ item.profession }}</small>
        </div>
      </article>
    </div>
  </aside>
</template>
