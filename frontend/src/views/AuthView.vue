<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { post } from '../api/client'
import type { AuthToken } from '../api/types'
import { auth } from '../stores/auth'

const router = useRouter()
const route = useRoute()
const mode = ref<'login' | 'register'>(route.query.tryb === 'rejestracja' ? 'register' : 'login')
const email = ref(mode.value === 'login' ? 'demo@atlas.pl' : '')
const userName = ref('')
const password = ref(mode.value === 'login' ? 'Grzybek123!' : '')
const error = ref('')
const busy = ref(false)

async function submit() {
  busy.value = true
  error.value = ''
  try {
    const token =
      mode.value === 'login'
        ? await post<AuthToken>('/users/auth/login', { email: email.value, password: password.value })
        : await post<AuthToken>('/users/auth/register', {
            email: email.value,
            userName: userName.value,
            password: password.value,
          })
    auth.signIn(token)
    router.push(typeof route.query.next === 'string' ? route.query.next : '/mapa')
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}

function switchMode(next: 'login' | 'register') {
  mode.value = next
  error.value = ''
  if (next === 'register') {
    email.value = ''
    password.value = ''
  }
}
</script>

<template>
  <table class="forumline auth">
    <tr>
      <th class="tabs">
        <button :class="{ active: mode === 'login' }" @click="switchMode('login')">Logowanie</button>
        <button :class="{ active: mode === 'register' }" @click="switchMode('register')">Rejestracja</button>
      </th>
    </tr>
    <tr>
      <td class="row1">
        <form @submit.prevent="submit">
          <label>E-mail <input v-model="email" type="email" required autocomplete="email" /></label>
          <label v-if="mode === 'register'">Nazwa użytkownika <input v-model="userName" required minlength="3" /></label>
          <label>Hasło <input v-model="password" type="password" required autocomplete="current-password" /></label>
          <p v-if="error" class="error gensmall">{{ error }}</p>
          <button class="main" :disabled="busy">{{ mode === 'login' ? 'Zaloguj' : 'Załóż konto' }}</button>
        </form>
      </td>
    </tr>
    <tr v-if="mode === 'login'"><td class="row2 gensmall">Konto demo: <b>demo@atlas.pl</b> / <b>Grzybek123!</b></td></tr>
  </table>
</template>

<style scoped>
.auth { max-width: 420px; margin: 20px auto; }
.tabs { display: flex; gap: 4px; }
.tabs button.active { background: linear-gradient(180deg, #8fb05c, #5d7c33); color: #fff !important; border-color: #3d5520; }
</style>
