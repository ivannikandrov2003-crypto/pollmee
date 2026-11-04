<script setup>
import { onMounted, ref } from "vue";

import AnswerDrawer from "./components/AnswerDrawer.vue";
import ChartView from "./components/ChartView.vue";
import ChatHistory from "./components/ChatHistory.vue";
import ChatPanel from "./components/ChatPanel.vue";
import RespondentPool from "./components/RespondentPool.vue";
import { useInterview } from "./composables/useInterview";

const count = ref(8);
const seed = ref("");
const title = ref("");
const objective = ref("");
const audience = ref("");
const state = useInterview();

function newChat() {
  if (state.loading.value) return;
  seed.value = "";
  title.value = "";
  objective.value = "";
  audience.value = "";
  state.newChat();
}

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
        :disabled="state.loading.value"
        @click="safely(state.stop)"
      >
        Завершить
      </button>
      <button v-else-if="state.interview.value" class="ghost" @click="newChat">Новый чат</button>
    </header>

    <div v-if="!state.interview.value" class="home-layout">
      <ChatHistory
        :interviews="state.history.value"
        :disabled="state.loading.value"
        @open="(id) => safely(() => state.open(id))"
        @new="newChat"
      />
      <section class="welcome">
        <p class="eyebrow">Новая исследовательская сессия</p>
        <h1>Спросите аудиторию<br /><em>до запуска поля.</em></h1>
        <p class="lead">Создайте пул респондентов, задавайте вопросы и сразу наблюдайте структуру ответов.</p>
        <form class="research-form" @submit.prevent="safely(() => state.start(count, seed, { title, objective, audience }))">
          <label>Название исследования<input v-model="title" maxlength="200" placeholder="Например, выбор продуктов" /></label>
          <label>Цель исследования<textarea v-model="objective" maxlength="4000" rows="2" placeholder="Что хотите узнать?" /></label>
          <label>Описание аудитории<textarea v-model="audience" maxlength="2000" rows="2" placeholder="Для описания исследования" /></label>
          <p class="form-note">Описание аудитории сохраняется в исследовании. Настройка состава пула по этому описанию пока не поддерживается.</p>
          <div class="start-form">
            <label>Респондентов<input v-model.number="count" required type="number" min="1" max="1000" /></label>
            <label>Seed (необязательно)<input v-model="seed" type="number" step="1" min="-9007199254740991" max="9007199254740991" placeholder="Случайный" /></label>
            <button class="primary" :disabled="state.loading.value">Начать интервью</button>
          </div>
          <p class="form-note">Внутри чата респонденты сохраняются. Для нового пула оставьте seed пустым; для повторения — укажите прежний seed при тех же данных и правилах.</p>
        </form>
        <p v-if="state.error.value" class="error">{{ state.error.value }}</p>
      </section>
    </div>

    <template v-else>
      <div class="session-title">
        <div>
          <p class="eyebrow">Сессия {{ state.interview.value.id.slice(0, 8) }} · Seed {{ state.interview.value.seed }}</p>
          <h1>{{ state.interview.value.title }}</h1>
          <p v-if="state.interview.value.objective" class="research-description">{{ state.interview.value.objective }}</p>
          <p v-if="state.interview.value.audience" class="research-description">Аудитория: {{ state.interview.value.audience }}</p>
          <p v-if="['rules', 'none', 'disabled', ''].includes(state.interview.value.provenance?.model_settings?.provider || '')" class="form-note">Режим без LLM: ответы из профилей и простые шаблоны.</p>
        </div>
      </div>
      <p v-if="state.error.value" class="error">{{ state.error.value }}</p>
      <div class="session-layout">
        <ChatHistory
          :interviews="state.history.value"
          :current-id="state.interview.value.id"
          :disabled="state.loading.value"
          @open="(id) => safely(() => state.open(id))"
          @new="newChat"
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
