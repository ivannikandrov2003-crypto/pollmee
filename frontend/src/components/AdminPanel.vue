<script setup>
import { onMounted, ref } from 'vue';
import { request, send } from '../api/client';

const props = defineProps({ user: { type: Object, required: true } });
const users = ref([]);
const busy = ref(false);
const error = ref('');

async function load() {
  users.value = (await request('/admin')).users;
}

async function changeStatus(user) {
  busy.value = true;
  error.value = '';
  try {
    await send(`/admin/users/${user.id}/active`, 'PUT', { enabled: !user.active });
    await load();
  } catch (caught) {
    error.value = caught.message;
  } finally {
    busy.value = false;
  }
}

onMounted(async () => {
  busy.value = true;
  try { await load(); }
  catch (caught) { error.value = caught.message; }
  finally { busy.value = false; }
});
</script>

<template>
  <section class="panel">
    <div class="panel-heading"><h2>Пользователи</h2></div>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="busy" class="muted">Подождите…</p>
    <div v-for="item in users" :key="item.id" class="management-form">
      <strong>{{ item.username }}</strong>
      <span>{{ item.platform_role === 'admin' ? 'Администратор' : 'Пользователь' }}</span>
      <span>{{ item.active ? 'Активен' : 'Заблокирован' }}</span>
      <button v-if="item.id !== props.user.id" class="ghost" :disabled="busy" @click="changeStatus(item)">
        {{ item.active ? 'Заблокировать' : 'Разблокировать' }}
      </button>
    </div>
  </section>
</template>
