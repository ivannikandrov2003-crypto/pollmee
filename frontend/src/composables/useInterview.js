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

  async function start(respondentCount, seed) {
    interview.value = await execute(() =>
      apiClient.startInterview({
        respondent_count: respondentCount,
        seed: seed === "" ? null : Number(seed),
      }),
    );
    profileQuality.value = await apiClient.getProfileQuality(interview.value.id);
    await refreshHistory();
  }

  async function ask(question) {
    if (!interview.value) return;
    pendingQuestion.value = question;
    try {
      const run = await execute(() => apiClient.askQuestion(interview.value.id, question));
      interview.value.questions.push(run);
      await refreshHistory();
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
    history.value = await apiClient.listInterviews();
  }

  async function open(interviewId) {
    interview.value = await execute(() => apiClient.getInterview(interviewId));
    profileQuality.value = await apiClient.getProfileQuality(interviewId);
    selectedRun.value = null;
    pendingQuestion.value = "";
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
