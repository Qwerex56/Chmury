<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, del, post, put } from '../api/client'
import type { Post, Thread } from '../api/types'
import { auth } from '../stores/auth'

const props = defineProps<{ id: string }>()
const router = useRouter()

const thread = ref<Thread | null>(null)
const reply = ref('')
const error = ref('')
const editingId = ref<string | null>(null)
const editText = ref('')

async function load() {
  try {
    thread.value = await api<Thread>(`/forum/threads/${props.id}`)
    error.value = ''
  } catch (e) {
    error.value = (e as Error).message
  }
}

async function send() {
  try {
    await post(`/forum/threads/${props.id}/posts`, { content: reply.value })
    reply.value = ''
    await load()
  } catch (e) {
    error.value = (e as Error).message
  }
}

function startEdit(p: Post) {
  editingId.value = p.id
  editText.value = p.content
}

async function saveEdit(p: Post) {
  try {
    await put(`/forum/threads/${props.id}/posts/${p.id}`, { content: editText.value })
    editingId.value = null
    await load()
  } catch (e) {
    error.value = (e as Error).message
  }
}

async function removePost(p: Post) {
  if (!confirm('Usunąć ten post?')) return
  try {
    await del(`/forum/threads/${props.id}/posts/${p.id}`)
    await load()
  } catch (e) {
    error.value = (e as Error).message
  }
}

async function removeThread() {
  if (!confirm('Usunąć cały wątek razem z odpowiedziami?')) return
  try {
    await del(`/forum/threads/${props.id}`)
    router.push('/forum')
  } catch (e) {
    error.value = (e as Error).message
  }
}

const date = (iso: string) => new Date(iso).toLocaleString('pl-PL', { dateStyle: 'medium', timeStyle: 'short' })

onMounted(load)
</script>

<template>
  <RouterLink to="/forum">← Wróć do forum</RouterLink>
  <p v-if="error" class="error">{{ error }}</p>
  <template v-if="thread">
    <div class="head">
      <h1 class="title">{{ thread.title }}</h1>
      <button v-if="auth.canManage(thread.authorId)" class="danger" @click="removeThread">Usuń wątek</button>
    </div>
    <p class="muted"><span class="badge">{{ thread.category }}</span> założony przez {{ thread.authorName }}</p>
    <p v-if="thread.findingId" class="small-text">
      📍 Wątek powiązany ze znaleziskiem:
      <RouterLink :to="{ path: '/mapa', query: { finding: thread.findingId } }">pokaż na mapie</RouterLink>
    </p>

    <article v-for="(p, index) in thread.posts" :key="p.id" class="card post">
      <header class="muted small-text">
        <span>
          <strong>{{ p.authorName }}</strong> · {{ date(p.createdAt) }}
          <em v-if="p.editedAt"> · edytowano {{ date(p.editedAt) }}</em>
        </span>
        <span v-if="auth.canManage(p.authorId) && editingId !== p.id" class="actions">
          <button class="link" @click="startEdit(p)">Edytuj</button>
          <button v-if="index > 0" class="link danger-link" @click="removePost(p)">Usuń</button>
        </span>
      </header>
      <form v-if="editingId === p.id" @submit.prevent="saveEdit(p)">
        <textarea v-model="editText" required />
        <div class="actions">
          <button>Zapisz</button>
          <button type="button" class="secondary" @click="editingId = null">Anuluj</button>
        </div>
      </form>
      <p v-else>{{ p.content }}</p>
    </article>

    <form v-if="auth.isLoggedIn" class="card" @submit.prevent="send">
      <label>Twoja odpowiedź <textarea v-model="reply" required /></label>
      <button>Odpowiedz</button>
    </form>
    <p v-else class="muted"><RouterLink to="/logowanie">Zaloguj się</RouterLink>, żeby odpowiedzieć.</p>
  </template>
</template>

<style scoped>
.head { display: flex; justify-content: space-between; align-items: center; gap: 1rem; margin-top: 1rem; }
.title { margin: 0; }
.post { margin-bottom: 0.75rem; }
.post header { display: flex; justify-content: space-between; gap: 0.5rem; flex-wrap: wrap; }
.post p { white-space: pre-line; margin: 0.5rem 0 0; }
.actions { display: flex; gap: 0.5rem; align-items: center; }
.danger-link { color: var(--danger) !important; }
</style>
