import { computed, ref } from "vue";

import { apiClient } from "../api/client";

export function useInterview() {
  const interview = ref(null);
  const history = ref([]);
  const selectedRun = ref(null);
  const pendingQuestion = ref("");
  const loading = ref(false);
  const error = ref("");
  const profileQuality = ref(null);
  const latestRun = computed(() => interview.value?.questions.at(-1) || null);

  async function execute(action) {
    loading.value = true;
    error.value = "";
    try {
      return await action();
    } catch (caught) {
      error.value = caught instanceof Error ? caught.message : "Неизвестная ошибка";
      throw caught;
    } finally {
      loading.value = false;
    }
  }

  async function start(respondentCount, seed, brief = {}) {
    await execute(async () => {
      interview.value = await apiClient.startInterview({
        respondent_count: respondentCount,
        seed: seed === "" || seed == null ? null : Number(seed),
        ...brief,
      });
      profileQuality.value = await apiClient.getProfileQuality(interview.value.id);
      await refreshHistory();
    });
  }

  async function ask(question) {
    if (!interview.value || loading.value) return;
    const current = interview.value;
    pendingQuestion.value = question;
    try {
      await execute(async () => {
        const run = await apiClient.askQuestion(current.id, question);
        current.questions.push(run);
        await refreshHistory();
      });
    } finally {
      pendingQuestion.value = "";
    }
  }

  async function stop() {
    if (interview.value?.status === "active") {
      await execute(() => apiClient.closeInterview(interview.value.id));
    }
    interview.value = null;
    profileQuality.value = null;
    selectedRun.value = null;
    pendingQuestion.value = "";
    await refreshHistory();
  }

  async function refreshHistory() {
    try {
      history.value = await apiClient.listInterviews();
    } catch (caught) {
      error.value = caught instanceof Error ? caught.message : "Не удалось загрузить историю";
      throw caught;
    }
  }

  async function open(interviewId) {
    if (loading.value) return;
    await execute(async () => {
      interview.value = await apiClient.getInterview(interviewId);
      profileQuality.value = await apiClient.getProfileQuality(interviewId);
      selectedRun.value = null;
      pendingQuestion.value = "";
    });
  }

  function newChat() {
    interview.value = null;
    profileQuality.value = null;
    selectedRun.value = null;
    pendingQuestion.value = "";
    error.value = "";
  }

  return {
    interview,
    history,
    pendingQuestion,
    latestRun,
    selectedRun,
    loading,
    error,
    profileQuality,
    start,
    ask,
    stop,
    open,
    newChat,
    refreshHistory,
  };
}
