<script setup>
import { nextTick, ref } from "vue";
import ChartView from "./ChartView.vue";

const props = defineProps({
  interviewId: { type: String, required: true },
  runs: { type: Array, default: () => [] },
  pendingQuestion: { type: String, default: "" },
  loading: Boolean,
  active: { type: Boolean, default: true },
});
const emit = defineEmits(["ask", "show-answers"]);
const question = ref("");
const conversation = ref(null);

async function submit() {
  const value = question.value.trim();
  if (value.length < 2 || props.loading || !props.active) return;
  emit("ask", value);
  question.value = "";
  await nextTick();
  conversation.value?.scrollTo({ top: conversation.value.scrollHeight, behavior: "smooth" });
}

function categoryCounts(run) {
  const counts = new Map();
  for (const answer of run.answers) {
    for (const category of answer.categories || []) {
      counts.set(category.label, (counts.get(category.label) || 0) + 1);
    }
  }
  return [...counts].map(([label, count]) => ({ label, count }));
}
</script>

<template>
  <section class="panel chat-panel">
    <div class="panel-heading">
      <div>
        <p class="eyebrow">Interview engine</p>
        <h2>Ход интервью</h2>
      </div>
      <span v-if="active" class="live"><i /> сессия активна</span>
      <span v-else class="closed">завершена</span>
    </div>
    <div ref="conversation" class="conversation">
      <div v-if="!runs.length" class="empty-state">
        <span>01</span>
        <h3>Задайте первый вопрос</h3>
        <p>Каждый участник ответит отдельно, затем система соберёт общую картину.</p>
      </div>
      <article v-for="run in runs" :key="run.id" class="run">
        <p v-if="run.author_name" class="question-author">{{ run.author_name }}</p>
        <p class="question">{{ run.question }}</p>
        <div class="summary-answer">
          <p>{{ run.analysis.summary }}</p>
          <div v-if="categoryCounts(run).length" class="run-categories">
            <span v-for="category in categoryCounts(run)" :key="category.label">
              {{ category.label }} <b>{{ category.count }}</b>
            </span>
          </div>
          <button class="answers-button" type="button" @click="emit('show-answers', run)">
            Ответы респондентов
            <span>{{ run.answers.length }}</span>
          </button>
        </div>
        <ChartView :interview-id="interviewId" :run="run" />
      </article>
      <article v-if="pendingQuestion" class="run pending-run" aria-live="polite">
        <p class="question">{{ pendingQuestion }}</p>
        <div class="pending-answer">
          <span class="loading-ring" aria-hidden="true" />
          <span>Собираем ответы респондентов…</span>
        </div>
      </article>
    </div>
    <form v-if="active" class="composer" @submit.prevent="submit">
      <textarea
        v-model="question"
        rows="2"
        placeholder="Что для вас важно при выборе продукта?"
        :disabled="loading"
        @keydown.enter.exact.prevent="submit"
      />
      <button class="primary" :disabled="loading || question.trim().length < 2">
        {{ loading ? "Собираем ответы…" : "Спросить" }}
      </button>
    </form>
  </section>
</template>
