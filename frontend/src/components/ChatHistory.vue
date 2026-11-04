<script setup>
defineProps({
  interviews: { type: Array, default: () => [] },
  currentId: { type: String, default: null },
  disabled: Boolean,
});
defineEmits(["open", "new"]);

function title(interview) {
  return interview.title || interview.questions.at(-1)?.question || "Новый чат";
}

function formatDate(value) {
  return new Intl.DateTimeFormat("ru", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}
</script>

<template>
  <aside class="chat-history">
    <div class="history-heading">
      <div>
        <p class="eyebrow">Архив</p>
        <h2>История чатов</h2>
      </div>
      <button type="button" class="history-new" title="Новый чат" :disabled="disabled" @click="$emit('new')">+</button>
    </div>
    <div v-if="interviews.length" class="history-list">
      <button
        v-for="item in interviews"
        :key="item.id"
        type="button"
        :disabled="disabled"
        class="history-item"
        :class="{ selected: item.id === currentId }"
        @click="$emit('open', item.id)"
      >
        <strong>{{ title(item) }}</strong>
        <span>{{ formatDate(item.updated_at) }} · {{ item.questions.length }} вопр.</span>
        <i :class="item.status">{{ item.status === "active" ? "активен" : "завершён" }}</i>
      </button>
    </div>
    <p v-else class="history-empty">Здесь появятся ваши исследовательские сессии.</p>
  </aside>
</template>
