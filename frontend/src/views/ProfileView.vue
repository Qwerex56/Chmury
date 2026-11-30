<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api, del, put } from '../api/client'
import type { Finding, ThreadSummary, UserView } from '../api/types'
import { auth } from '../stores/auth'

const me = ref<UserView | null>(null)
const findings = ref<Finding[]>([])
const threads = ref<ThreadSummary[]>([])
const error = ref('')

const currentPassword = ref('')
const newPassword = ref('')
const passwordMessage = ref('')
const passwordError = ref('')

async function load() {
  try {
    const [user, myFindings, myThreads] = await Promise.all([
      api<UserView>('/users/me'),
      api<Finding[]>('/map/findings?mine=true'),
      api<ThreadSummary[]>('/forum/threads?mine=true'),
    ])
    me.value = user
    findings.value = myFindings
    threads.value = myThreads
  } catch (e) {
    error.value = (e as Error).message
  }
}

async function changePassword() {
  passwordMessage.value = ''
  passwordError.value = ''
  try {
    await put('/users/me/password', { currentPassword: currentPassword.value, newPassword: newPassword.value })
    currentPassword.value = ''
    newPassword.value = ''
    passwordMessage.value = 'Hasło zostało zmienione.'
  } catch (e) {
    passwordError.value = (e as Error).message
  }
}

async function removeFinding(f: Finding) {
  if (!confirm(`Usunąć znalezisko „${f.speciesName}”?`)) return
  try {
    await del(`/map/findings/${f.id}`)
    findings.value = findings.value.filter((x) => x.id !== f.id)
  } catch (e) {
    error.value = (e as Error).message
  }
}

const date = (iso: string) => new Date(iso).toLocaleDateString('pl-PL', { dateStyle: 'medium' })

onMounted(load)
</script>

<template>
  <h1>Mój profil</h1>
  <p v-if="error" class="error">{{ error }}</p>

  <div class="layout">
    <section class="card">
      <h2>{{ me?.userName ?? auth.user?.userName }}</h2>
      <p class="muted">{{ me?.email }}</p>
      <p class="small-text">
        <span class="badge">{{ me?.role === 'Moderator' ? 'moderator' : 'grzybiarz' }}</span>
        <template v-if="me"> · w atlasie od {{ date(me.createdAt) }}</template>
      </p>
      <div class="counters">
        <div><strong>{{ findings.length }}</strong><span class="muted small-text">znalezisk</span></div>
        <div><strong>{{ threads.length }}</strong><span class="muted small-text">wątków</span></div>
      </div>

      <hr />
      <form @submit.prevent="changePassword">
        <h3>Zmiana hasła</h3>
        <label>Obecne hasło <input v-model="currentPassword" type="password" required autocomplete="current-password" /></label>
        <label>Nowe hasło <input v-model="newPassword" type="password" required minlength="8" autocomplete="new-password" /></label>
        <p v-if="passwordMessage" class="ok small-text">{{ passwordMessage }}</p>
        <p v-if="passwordError" class="error small-text">{{ passwordError }}</p>
        <button>Zmień hasło</button>
      </form>
    </section>

    <div class="lists">
      <section class="card">
        <h2>Moje znaleziska</h2>
        <p v-if="!findings.length" class="muted">
          Nie masz jeszcze znalezisk. <RouterLink to="/mapa">Kliknij w mapę</RouterLink>, żeby dodać pierwsze.
        </p>
        <ul class="list">
          <li v-for="f in findings" :key="f.id">
            <span class="dot" :style="{ background: f.color }" />
            <div class="grow">
              <strong>{{ f.speciesName }}</strong>
              <span class="muted small-text"> · {{ date(f.foundAt) }}</span>
              <p v-if="f.note" class="small-text muted note">{{ f.note }}</p>
            </div>
            <RouterLink :to="{ path: '/mapa', query: { finding: f.id } }" class="small-text">mapa</RouterLink>
            <button class="link danger-link" @click="removeFinding(f)">usuń</button>
          </li>
        </ul>
      </section>

      <section class="card">
        <h2>Moje wątki</h2>
        <p v-if="!threads.length" class="muted">Nie założyłeś(-aś) jeszcze wątku.</p>
        <ul class="list">
          <li v-for="t in threads" :key="t.id">
            <div class="grow">
              <RouterLink :to="`/forum/${t.id}`"><strong>{{ t.title }}</strong></RouterLink>
              <span class="muted small-text"> · {{ t.category }} · {{ t.postCount }} postów</span>
            </div>
          </li>
        </ul>
      </section>
    </div>
  </div>
</template>

<style scoped>
.layout { display: grid; grid-template-columns: 340px 1fr; gap: 1rem; align-items: start; }
.lists { display: grid; gap: 1rem; }
.counters { display: flex; gap: 2rem; margin-top: 1rem; }
.counters div { display: flex; flex-direction: column; }
.counters strong { font-size: 1.8rem; color: var(--cap); }
hr { border: 0; border-top: 1px solid var(--line); margin: 1.25rem 0; }
.list { list-style: none; padding: 0; margin: 0; display: grid; gap: 0.6rem; }
.list li { display: flex; align-items: center; gap: 0.75rem; border-bottom: 1px solid var(--line); padding-bottom: 0.5rem; }
.grow { flex: 1; }
.note { margin: 0.2rem 0 0; }
.dot { width: 12px; height: 12px; border-radius: 50%; flex-shrink: 0; }
.ok { color: var(--forest); }
.danger-link { color: var(--danger) !important; }
@media (max-width: 800px) { .layout { grid-template-columns: 1fr; } }
</style>
