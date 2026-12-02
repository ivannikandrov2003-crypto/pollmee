<script setup>
import { ref } from "vue";
import { send, setCsrfToken } from "../api/client";
import PasswordInput from "./PasswordInput.vue";
const emit = defineEmits(["login"]);
const mode = ref('login');
const username = ref('');
const password = ref('');
const repeat = ref('');
const recovery = ref('');
const issuedCode = ref('');
const savedCode = ref(false);
const copiedCode = ref(false);
const copyError = ref('');
const busy = ref(false);
const error = ref('');
function changeMode(value) { mode.value = value; error.value = ''; password.value = ''; repeat.value = ''; }
async function copyRecoveryCode() {
  copyError.value = '';
  copiedCode.value = false;
  try {
    await navigator.clipboard.writeText(issuedCode.value);
    copiedCode.value = true;
  } catch {
    copyError.value = 'Не удалось скопировать код. Скопируйте его вручную.';
  }
}
async function submit() {
  error.value = '';
  if (mode.value !== 'login' && password.value !== repeat.value) { error.value = 'Пароли не совпадают.'; return; }
  busy.value = true;
  try {
    if (mode.value === 'login') {
      const session = await send('/auth/login', 'POST', { username: username.value, password: password.value });
      setCsrfToken(session.csrf_token);
      password.value = '';
      emit('login', session);
    } else {
      const result = await send(mode.value === 'register' ? '/auth/register' : '/auth/recover', 'POST', {
        username: username.value, password: password.value,
        ...(mode.value === 'recover' ? { recovery_code: recovery.value } : {}),
      });
      copiedCode.value = false;
      copyError.value = '';
      issuedCode.value = result.recovery_code;
      recovery.value = ''; password.value = ''; repeat.value = '';
    }
  } catch (caught) { error.value = caught.message; }
  finally { busy.value = false; }
}
</script>
<template>
  <section class="auth-panel panel">
    <template v-if="issuedCode">
      <p class="eyebrow">Сохраните доступ к аккаунту</p><h1>Код восстановления</h1>
      <p>Сохраните этот код в надёжном месте. Мы показываем его один раз. Он понадобится, если вы забудете пароль. После восстановления прежний код больше не действует.</p>
      <div class="recovery-code-row">
        <code class="secret-code">{{ issuedCode }}</code>
        <button class="ghost" type="button" @click="copyRecoveryCode">
          <span aria-live="polite">{{ copiedCode ? 'Скопировано' : 'Копировать' }}</span>
        </button>
      </div>
      <p v-if="copyError" class="error" role="alert">{{ copyError }}</p>
      <label class="check-label"><input v-model="savedCode" type="checkbox" /> Я сохранил код восстановления</label>
      <button class="primary" :disabled="!savedCode" @click="issuedCode = ''; savedCode = false; changeMode('login')">Перейти ко входу</button>
    </template>
    <template v-else>
      <p class="eyebrow">Рабочее пространство Pollmee</p>
      <h1>{{ mode === 'login' ? 'Вход' : mode === 'register' ? 'Регистрация' : 'Восстановление доступа' }}</h1>
      <p>{{ mode === 'register' ? 'Создайте аккаунт для своих исследований.' : mode === 'recover' ? 'Введите личный код восстановления и задайте новый пароль.' : 'Войдите, чтобы продолжить работу со своими исследованиями.' }}</p>
      <form class="auth-form" @submit.prevent="submit">
        <label>Имя пользователя<input v-model="username" required minlength="3" maxlength="40" autocomplete="username" :disabled="busy" /></label>
        <label v-if="mode === 'recover'">Код восстановления<input v-model="recovery" required minlength="20" maxlength="200" autocomplete="off" :disabled="busy" /></label>
        <div class="auth-field">
          <label for="auth-password">{{ mode === 'recover' ? 'Новый пароль' : 'Пароль' }}</label>
          <PasswordInput :key="`${mode}-password`" id="auth-password" v-model="password" required :minlength="mode === 'login' ? 1 : 8" maxlength="128" :autocomplete="mode === 'login' ? 'current-password' : 'new-password'" :disabled="busy" />
        </div>
        <div v-if="mode !== 'login'" class="auth-field">
          <label for="auth-password-repeat">Повтор пароля</label>
          <PasswordInput :key="`${mode}-repeat`" id="auth-password-repeat" v-model="repeat" required minlength="8" maxlength="128" autocomplete="new-password" :disabled="busy" />
        </div>
        <p v-if="mode !== 'login'" class="account-note">Пароль: от 8 символов. Логин: 3–40 латинских букв, цифры, точка, дефис или подчёркивание.</p>
        <p v-if="error" class="error" role="alert">{{ error }}</p>
        <button class="primary" :disabled="busy">{{ busy ? 'Подождите…' : mode === 'login' ? 'Войти' : mode === 'register' ? 'Зарегистрироваться' : 'Сменить пароль' }}</button>
      </form>
      <div class="auth-links"><button v-if="mode !== 'login'" class="ghost" :disabled="busy" @click="changeMode('login')">Уже есть аккаунт</button><button v-if="mode !== 'register'" class="ghost" :disabled="busy" @click="changeMode('register')">Регистрация</button><button v-if="mode === 'login'" class="ghost" :disabled="busy" @click="changeMode('recover')">Забыли пароль?</button></div>
    </template>
  </section>
</template>
