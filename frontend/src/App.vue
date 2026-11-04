<script setup>
import { onMounted, ref } from "vue";

import AnswerDrawer from "./components/AnswerDrawer.vue";
import ChartView from "./components/ChartView.vue";
import ChatHistory from "./components/ChatHistory.vue";
import ChatPanel from "./components/ChatPanel.vue";
import RespondentPool from "./components/RespondentPool.vue";
import { useInterview } from "./composables/useInterview";

const count = ref(8);
const seed = ref(42);
const state = useInterview();

async function safely(action) {
  try { await action(); } catch { /* error is rendered from the composable */ }
}

onMounted(() => safely(state.refreshHistory));
</script>

<template>
  <main>
    <header>
      <a class="brand" href="#"><span>P</span> pollmee</a>
      <p>Исследования с синтетическими респондентами</p>
      <button
        v-if="state.interview.value?.status === 'active'"
        class="ghost"
        @click="safely(state.stop)"
      >
        Завершить
      </button>
      <button v-else-if="state.interview.value" class="ghost" @click="state.newChat">Новый чат</button>
    </header>

    <div v-if="!state.interview.value" class="home-layout">
      <ChatHistory
        :interviews="state.history.value"
        @open="(id) => safely(() => state.open(id))"
        @new="state.newChat"
      />
      <section class="welcome">
        <p class="eyebrow">Новая исследовательская сессия</p>
        <h1>Спросите аудиторию<br /><em>до запуска поля.</em></h1>
        <p class="lead">Создайте пул респондентов, задавайте вопросы и сразу наблюдайте структуру ответов.</p>
        <form class="start-form" @submit.prevent="safely(() => state.start(count, seed))">
          <label>Респондентов<input v-model.number="count" type="number" min="1" max="1000" /></label>
          <label>Seed<input v-model="seed" type="number" /></label>
          <button class="primary" :disabled="state.loading.value">Начать интервью</button>
        </form>
        <p v-if="state.error.value" class="error">{{ state.error.value }}</p>
      </section>
    </div>

    <template v-else>
      <div class="session-title">
        <div><p class="eyebrow">Сессия {{ state.interview.value.id.slice(0, 8) }}</p><h1>Исследовательская комната</h1></div>
      </div>
      <p v-if="state.error.value" class="error">{{ state.error.value }}</p>
      <div class="session-layout">
        <ChatHistory
          :interviews="state.history.value"
          :current-id="state.interview.value.id"
          @open="(id) => safely(() => state.open(id))"
          @new="state.newChat"
        />
        <div class="workspace">
        <RespondentPool :respondents="state.interview.value.respondents" />
        <ChatPanel
          :runs="state.interview.value.questions"
          :pending-question="state.pendingQuestion.value"
          :loading="state.loading.value"
          :active="state.interview.value.status === 'active'"
          @ask="(question) => safely(() => state.ask(question))"
          @show-answers="state.selectedRun.value = $event"
        />
        <ChartView
          :interview-id="state.interview.value.id"
          :run="state.latestRun.value"
          :quality="state.profileQuality.value"
        />
        </div>
      </div>
    </template>
    <AnswerDrawer :run="state.selectedRun.value" @close="state.selectedRun.value = null" />
  </main>
</template>
