<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";

import AccountMenu from "./components/AccountMenu.vue";
import AuthPanel from "./components/AuthPanel.vue";
import AdminPanel from "./components/AdminPanel.vue";
import { request, send, setCsrfToken } from "./api/client";
import AnswerDrawer from "./components/AnswerDrawer.vue";
import ChatHistory from "./components/ChatHistory.vue";
import ChatPanel from "./components/ChatPanel.vue";
import RespondentPool from "./components/RespondentPool.vue";
import { useInterview } from "./composables/useInterview";

const count = ref(8);
const seed = ref("");
const state = useInterview();
const session = ref(null);
const authLoading = ref(true);
const accountError = ref('');
const topicId = ref('');
const managementOpen = ref(false);
const topics = computed(() => session.value?.topics || []);
function applySession(value) {
  accountError.value = '';
  session.value = value;
  setCsrfToken(value.csrf_token);
}
function clearSession() {
  session.value = null; setCsrfToken(''); topicId.value = '';
  state.newChat(); state.history.value = []; managementOpen.value = false;
}
function showWorkspace(manage) {
  managementOpen.value = manage;
  window.scrollTo({ top: 0, behavior: 'smooth' });
}
async function logout() {
  try { await send('/auth/logout', 'POST'); clearSession(); }
  catch (caught) { accountError.value = caught.message; }
}
watch(() => session.value?.user.id, async (id) => {
  state.newChat(); state.history.value = [];
  if (id) await safely(state.refreshHistory);
});
watch(topics, (values) => { if (!values.some((item) => item.id === topicId.value)) topicId.value = values[0]?.id || ''; });

const profilesOpen = ref(false);

watch(() => state.interview.value?.id, () => { profilesOpen.value = false; });

function showAnswers(run) {
  profilesOpen.value = false;
  state.selectedRun.value = run;
}

function newChat() {
  if (state.loading.value) return;
  seed.value = "";
  state.newChat();
}

async function safely(action) {
  try { await action(); } catch { /* error is rendered from the composable */ }
}

onMounted(async () => {
  window.addEventListener('pollmee:unauthorized', clearSession);
  try { applySession(await request('/auth/me')); }
  catch (caught) { if (caught.status !== 401) accountError.value = caught.message; }
  finally { authLoading.value = false; }
});
onBeforeUnmount(() => window.removeEventListener('pollmee:unauthorized', clearSession));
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
      <AccountMenu v-if="session" :username="session.user.username" :disabled="state.loading.value" :management-open="managementOpen" :admin="session.user.platform_role === 'admin'" @researches="showWorkspace(false)" @manage="showWorkspace(true)" @logout="logout" />
    </header>

    <p v-if="accountError" class="error" role="alert">{{ accountError }}</p>
    <p v-if="authLoading" class="muted">Загружаем рабочее пространство…</p>
    <AuthPanel v-else-if="!session" @login="applySession" />
    <template v-else>
      <AdminPanel v-if="managementOpen && session.user.platform_role === 'admin'" :user="session.user" />
      <template v-else>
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
        <p v-if="!topics.length" class="account-note">Нет доступных тематик. Обратитесь к администратору.</p>
        <form class="start-form" @submit.prevent="safely(() => state.start(count, seed, { topic_id: topicId }))">
          <label>Тематика<select v-model="topicId" required :disabled="state.loading.value"><option v-if="!topics.length" value="">Нет доступных тематик</option><option v-for="topic in topics" :key="topic.id" :value="topic.id">{{ topic.title }}</option></select></label>
          <label>Респондентов<input v-model.number="count" required type="number" min="1" max="1000" /></label>
          <label>Seed<input v-model="seed" type="number" step="1" min="-9007199254740991" max="9007199254740991" /></label>
          <button class="primary" :disabled="state.loading.value || !topicId">Начать интервью</button>
        </form>
        <p v-if="state.error.value" class="error">{{ state.error.value }}</p>
      </section>
    </div>

    <template v-else>
      <div class="session-title">
        <div><p class="eyebrow">{{ state.interview.value.topic_title }} · Сессия {{ state.interview.value.id.slice(0, 8) }}</p><h1>Исследовательская комната</h1></div>
        <button class="ghost" type="button" aria-haspopup="dialog" @click="profilesOpen = true">
          Посмотреть профили · {{ state.interview.value.respondents.length }}
        </button>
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
        <ChatPanel
          :key="state.interview.value.id"
          :interview-id="state.interview.value.id"
          :runs="state.interview.value.questions"
          :pending-question="state.pendingQuestion.value"
          :loading="state.loading.value"
          :active="state.interview.value.status === 'active'"
          @ask="(question) => safely(() => state.ask(question))"
          @show-answers="showAnswers"
        />
        </div>
      </div>
      <RespondentPool
        :respondents="state.interview.value.respondents"
        :open="profilesOpen"
        @close="profilesOpen = false"
      />
    </template>
      </template>
    </template>
    <AnswerDrawer :run="state.selectedRun.value" @close="state.selectedRun.value = null" />
  </main>
</template>
