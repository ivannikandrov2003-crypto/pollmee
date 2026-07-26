<script setup>
defineProps({ run: { type: Object, default: null } });
defineEmits(["close"]);
</script>

<template>
  <div v-if="run" class="drawer-backdrop" @click.self="$emit('close')">
    <aside class="drawer">
      <button class="close" type="button" aria-label="Закрыть" @click="$emit('close')">×</button>
      <p class="eyebrow">Ответы респондентов · {{ run.answers.length }}</p>
      <h2>{{ run.question }}</h2>
      <div class="drawer-answers">
        <article v-for="answer in run.answers" :key="answer.respondent_id" class="drawer-answer">
          <p class="answer-respondent">
            {{ answer.respondent_id.replace("respondent_", "R-") }}
          </p>
          <p>{{ answer.text }}</p>
          <div v-if="answer.categories?.length" class="answer-categories">
            <span
              v-for="category in answer.categories"
              :key="`${category.dimension_id}:${category.category_id}`"
              class="category-chip"
            >
              {{ category.label }}
              <small v-if="category.confidence != null">
                {{ Math.round(category.confidence * 100) }}%
              </small>
            </span>
          </div>
          <small>
            {{ answer.source }} · {{ answer.provider || "без провайдера" }} ·
            {{ answer.latency_ms }} мс
          </small>
        </article>
      </div>
    </aside>
  </div>
</template>
