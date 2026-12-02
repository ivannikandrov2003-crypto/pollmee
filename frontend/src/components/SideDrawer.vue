<script setup>
import { nextTick, onBeforeUnmount, ref, watch } from "vue";

const props = defineProps({
  open: Boolean,
  title: { type: String, required: true },
  titleId: { type: String, required: true },
  eyebrow: { type: String, default: "" },
});
const emit = defineEmits(["close"]);
const dialog = ref(null);
let previousOverflow;

function closeDialog() {
  dialog.value?.close();
  if (previousOverflow !== undefined) {
    document.body.style.overflow = previousOverflow;
    previousOverflow = undefined;
  }
}

watch(() => props.open, async (open) => {
  if (!open) {
    closeDialog();
    return;
  }
  await nextTick();
  if (props.open && dialog.value && !dialog.value.open) {
    previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    dialog.value.showModal();
  }
}, { immediate: true });

onBeforeUnmount(closeDialog);
</script>

<template>
  <dialog
    ref="dialog"
    class="side-drawer"
    :aria-labelledby="titleId"
    @cancel.prevent="emit('close')"
    @click="(event) => { if (event.target === dialog) emit('close'); }"
  >
    <div class="drawer-shell">
      <div class="drawer-header">
        <div class="drawer-heading">
          <p v-if="eyebrow" class="eyebrow">{{ eyebrow }}</p>
          <h2 :id="titleId">{{ title }}</h2>
        </div>
        <button class="drawer-close" type="button" aria-label="Закрыть" autofocus @click="emit('close')">×</button>
      </div>
      <div class="drawer-body" tabindex="0" aria-label="Содержимое панели"><slot /></div>
    </div>
  </dialog>
</template>
