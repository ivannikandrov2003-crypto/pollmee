<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue';
const props = defineProps({ username: String, disabled: Boolean, managementOpen: Boolean, admin: Boolean });
const emit = defineEmits(['researches', 'manage', 'logout']);
const open = ref(false);
const root = ref(null);
const trigger = ref(null);
function choose(action) { if (props.disabled) return; open.value = false; emit(action); }
function outside(event) { if (!root.value?.contains(event.target)) open.value = false; }
function escape(event) { if (event.key === 'Escape' && open.value) { open.value = false; trigger.value?.focus(); } }
onMounted(() => { document.addEventListener('pointerdown', outside); document.addEventListener('keydown', escape); });
onBeforeUnmount(() => { document.removeEventListener('pointerdown', outside); document.removeEventListener('keydown', escape); });
</script>
<template>
  <div ref="root" class="account-menu" @focusout="(event) => { if (!event.currentTarget.contains(event.relatedTarget)) open = false; }">
    <button ref="trigger" class="ghost account-trigger" :aria-expanded="open" aria-controls="account-actions" @click="open = !open">
      <span class="account-avatar" aria-hidden="true">{{ username?.slice(0, 1).toUpperCase() }}</span>
      <span class="account-name">{{ username }}</span><span aria-hidden="true">⌄</span>
    </button>
    <nav v-if="open" id="account-actions" class="account-dropdown" aria-label="Профиль">
      <p class="account-caption">{{ username }}</p>
      <button :disabled="disabled" :aria-current="!managementOpen ? 'page' : undefined" @click="choose('researches')">Исследования</button>
      <button v-if="admin" :disabled="disabled" :aria-current="managementOpen ? 'page' : undefined" @click="choose('manage')">Пользователи</button>
      <button class="account-logout" :disabled="disabled" @click="choose('logout')">Выйти</button>
    </nav>
  </div>
</template>
