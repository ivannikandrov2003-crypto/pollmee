<script setup>
import { nextTick, ref, watch } from "vue";

defineOptions({ inheritAttrs: false });
const props = defineProps({ modelValue: { type: String, default: "" } });
const emit = defineEmits(["update:modelValue"]);
const visible = ref(false);
const input = ref(null);

async function toggle() {
  const start = input.value?.selectionStart;
  const end = input.value?.selectionEnd;
  visible.value = !visible.value;
  await nextTick();
  input.value?.focus({ preventScroll: true });
  if (start != null && end != null) input.value?.setSelectionRange(start, end);
}

watch(() => props.modelValue, (value) => { if (!value) visible.value = false; });
</script>

<template>
  <div class="password-field">
    <input
      ref="input"
      v-bind="$attrs"
      :type="visible ? 'text' : 'password'"
      :value="modelValue"
      @input="emit('update:modelValue', $event.target.value)"
    />
    <button
      type="button"
      class="password-toggle"
      :disabled="$attrs.disabled"
      :aria-label="visible ? 'Скрыть пароль' : 'Показать пароль'"
      :aria-pressed="visible"
      :aria-controls="$attrs.id"
      @click="toggle"
    >
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z" />
        <circle cx="12" cy="12" r="3" />
        <path v-if="visible" d="m3 3 18 18" />
      </svg>
    </button>
  </div>
</template>
