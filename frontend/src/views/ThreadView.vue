<script setup lang="ts">
import { nextTick, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, del, post, put } from '../api/client'
import type { Post, Thread } from '../api/types'
import { auth } from '../stores/auth'
import { avatarUrl, forumDate, quoteOf, renderPost, signatureFor } from '../forum'

const props = defineProps<{ id: string }>()
const router = useRouter()

const thread = ref<Thread | null>(null)
const reply = ref('')
const replyBox = ref<HTMLTextAreaElement>()
const error = ref('')
const editingId = ref<string | null>(null)
const editText = ref('')
const sending = ref(false)

async function load() {
  try {
    thread.value = await api<Thread>(`/forum/threads/${props.id}`)
    error.value = ''
  } catch (e) {
    error.value = (e as Error).message
  }
}

async function send() {
  sending.value = true
  try {
    await post(`/forum/threads/${props.id}/posts`, { content: reply.value })
    reply.value = ''
    await load()
    await nextTick()
    document.querySelector('.post-row:last-of-type')?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    sending.value = false
  }
}

async function quote(p: Post) {
  reply.value += quoteOf(p.authorName, p.content)
  await nextTick()
  replyBox.value?.focus()
  replyBox.value?.scrollIntoView({ behavior: 'smooth', block: 'center' })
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
  if (!confirm('Usunąć cały temat razem z odpowiedziami?')) return
  try {
    await del(`/forum/threads/${props.id}`)
    router.push('/forum')
  } catch (e) {
    error.value = (e as Error).message
  }
}

function onReplyKey(e: KeyboardEvent) {
  if ((e.ctrlKey || e.metaKey) && e.key === 'Enter' && reply.value.trim()) send()
}

onMounted(load)
</script>

<template>
  <div class="breadcrumbs">
    <RouterLink to="/">Atlas Grzybów</RouterLink>
    <RouterLink to="/forum">Forum</RouterLink>
    <span v-if="thread">{{ thread.category }}</span>
  </div>
  <p v-if="error" class="error">{{ error }}</p>

  <template v-if="thread">
    <div class="toolbar">
      <h1>{{ thread.title }}</h1>
      <div class="buttons">
        <RouterLink v-if="thread.findingId" :to="{ path: '/mapa', query: { finding: thread.findingId } }" class="button">📍 Pokaż na mapie</RouterLink>
        <button v-if="auth.canManage(thread.authorId)" class="danger" @click="removeThread">Usuń temat</button>
      </div>
    </div>

    <table class="forumline posts">
      <tr><th class="author-col">Autor</th><th>Wiadomość</th></tr>
      <template v-for="(p, index) in thread.posts" :key="p.id">
        <tr class="post-row">
          <td class="row1 author-col" rowspan="2">
            <a :id="`p${index + 1}`" />
            <b class="name">{{ p.authorName }}</b>
            <div class="gensmall rank">{{ p.authorId === thread.authorId ? 'Autor tematu' : 'Grzybiarz' }}</div>
            <img :src="avatarUrl(p.authorName)" alt="" width="64" height="64" class="avatar" />
          </td>
          <td class="row1 post-head gensmall">
            <span>
              <a :href="`#p${index + 1}`">#{{ index + 1 }}</a>
              · <b>Wysłany:</b> {{ forumDate(p.createdAt) }}
              · <b>Temat:</b> {{ index === 0 ? thread.title : `Re: ${thread.title}` }}
            </span>
            <span v-if="editingId !== p.id" class="post-buttons">
              <button v-if="auth.isLoggedIn" @click="quote(p)">cytuj</button>
              <button v-if="auth.canManage(p.authorId)" @click="startEdit(p)">edytuj</button>
              <button v-if="index > 0 && auth.canManage(p.authorId)" class="danger" @click="removePost(p)">usuń</button>
            </span>
          </td>
        </tr>
        <tr>
          <td class="row1 post-body">
            <form v-if="editingId === p.id" @submit.prevent="saveEdit(p)">
              <textarea v-model="editText" required />
              <div class="edit-buttons">
                <button class="main">Zapisz</button>
                <button type="button" @click="editingId = null">Anuluj</button>
              </div>
            </form>
            <template v-else>
              <!-- renderPost ucieka cały tekst, a wstawia tylko własne znaczniki cytatu i formatowania -->
              <div class="postbody" v-html="renderPost(p.content)" />
              <div v-if="p.editedAt" class="gensmall muted edited">Ostatnio edytowany {{ forumDate(p.editedAt) }}</div>
              <div class="signature gensmall">_________________<br />{{ signatureFor(p.authorName) }}</div>
            </template>
          </td>
        </tr>
        <tr class="spacer-row"><td colspan="2" /></tr>
      </template>
    </table>

    <table v-if="auth.isLoggedIn" class="forumline">
      <tr><th>Szybka odpowiedź</th></tr>
      <tr>
        <td class="row2">
          <form @submit.prevent="send">
            <textarea ref="replyBox" v-model="reply" required placeholder="Treść odpowiedzi… (Ctrl+Enter wysyła)" @keydown="onReplyKey" />
            <div class="reply-buttons">
              <button class="main" :disabled="sending">{{ sending ? 'Wysyłanie…' : 'Wyślij odpowiedź' }}</button>
              <span class="gensmall muted">[b]pogrubienie[/b] · [i]kursywa[/i] · „cytuj” przy poście wstawia cytat</span>
            </div>
          </form>
        </td>
      </tr>
    </table>
    <p v-else class="gensmall"><RouterLink to="/logowanie">Zaloguj się</RouterLink>, żeby odpowiedzieć.</p>
  </template>
</template>

<style scoped>
.toolbar { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 8px; }
.toolbar h1 { margin: 0; }
.buttons { display: flex; gap: 6px; }
.author-col { width: 150px; text-align: center; }
.name { color: var(--olive-dark); font-size: 12px; }
.rank { color: var(--cap); margin: 2px 0 6px; }
.avatar { border: 1px solid var(--border-light); background: #fff; image-rendering: auto; }
.post-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; border-bottom: 1px dashed var(--border-light) !important; }
.post-buttons { display: flex; gap: 4px; white-space: nowrap; }
.post-buttons button { padding: 0 6px; font-size: 10px; }
.post-body { min-height: 90px; }
.postbody { font-size: 12px; line-height: 1.6; min-height: 50px; word-wrap: break-word; }
.postbody :deep(.quote) { margin: 6px 0 8px; padding: 6px 8px; background: #fffef6; border: 1px solid var(--border-light); font-size: 11px; }
.postbody :deep(.quote-head) { font-weight: bold; color: var(--muted); margin-bottom: 3px; }
.edited { margin-top: 8px; font-style: italic; }
.signature { margin-top: 10px; color: var(--muted); }
.edit-buttons, .reply-buttons { display: flex; gap: 8px; align-items: center; margin-top: 6px; }
</style>
