<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api, post, query } from '../api/client'
import type { ForumCategory, ThreadSummary } from '../api/types'
import { auth } from '../stores/auth'
import { forumDate } from '../forum'

const categories: { name: ForumCategory; description: string }[] = [
  { name: 'Dyskusje', description: 'Rozmowy o wszystkim, co rośnie w lesie' },
  { name: 'Znaleziska', description: 'Wasze zbiory prosto z mapy' },
  { name: 'Pytania', description: 'Co to za grzyb? Pomóżcie oznaczyć!' },
  { name: 'Przepisy', description: 'Marynaty, sosy, suszenie i inne cuda' },
]
const router = useRouter()

const category = ref<ForumCategory | ''>('')
const search = ref('')
const mine = ref(false)
let searchTimer: ReturnType<typeof setTimeout> | undefined
const threads = ref<ThreadSummary[]>([])
const loading = ref(true)
const error = ref('')

const showForm = ref(false)
const title = ref('')
const newCategory = ref<ForumCategory>('Dyskusje')
const content = ref('')

const currentCategory = computed(() => categories.find((c) => c.name === category.value))
const isNew = (t: ThreadSummary) => Date.now() - new Date(t.lastActivityAt).getTime() < 2 * 24 * 3600 * 1000
const isHot = (t: ThreadSummary) => t.postCount >= 10

async function load() {
  loading.value = true
  try {
    threads.value = await api<ThreadSummary[]>(
      `/forum/threads?${query({ category: category.value, q: search.value.trim(), mine: mine.value || undefined })}`,
    )
    error.value = ''
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}

async function create() {
  try {
    const { id } = await post<{ id: string }>('/forum/threads', {
      title: title.value,
      category: newCategory.value,
      content: content.value,
    })
    router.push(`/forum/${id}`)
  } catch (e) {
    error.value = (e as Error).message
  }
}

function openNew() {
  newCategory.value = category.value || 'Dyskusje'
  showForm.value = !showForm.value
}

onMounted(load)
watch([category, mine], load)
watch(search, () => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(load, 300)
})
</script>

<template>
  <div class="breadcrumbs">
    <RouterLink to="/">Atlas Grzybów</RouterLink>
    <a href="#" @click.prevent="category = ''">Forum</a>
    <span v-if="currentCategory">{{ currentCategory.name }}</span>
  </div>

  <div class="toolbar">
    <h1>{{ currentCategory ? currentCategory.name : 'Forum grzybiarzy' }}</h1>
    <button v-if="auth.isLoggedIn" class="main" @click="openNew">{{ showForm ? 'Anuluj' : '✎ Nowy temat' }}</button>
    <RouterLink v-else to="/logowanie" class="button">Zaloguj się, by pisać</RouterLink>
  </div>

  <form v-if="showForm" class="new-topic" @submit.prevent="create">
    <table class="forumline">
      <tr><th colspan="2">Napisz nowy temat</th></tr>
      <tr>
        <td class="row2 label-cell"><b>Temat</b></td>
        <td class="row1"><input v-model="title" required minlength="3" maxlength="200" /></td>
      </tr>
      <tr>
        <td class="row2 label-cell"><b>Dział</b></td>
        <td class="row1">
          <select v-model="newCategory">
            <option v-for="c in categories" :key="c.name">{{ c.name }}</option>
          </select>
        </td>
      </tr>
      <tr>
        <td class="row2 label-cell"><b>Treść</b><br /><span class="gensmall muted">[b]pogrubienie[/b]<br />[i]kursywa[/i]</span></td>
        <td class="row1"><textarea v-model="content" required /></td>
      </tr>
      <tr><td colspan="2" class="cat center"><button class="main">Wyślij</button></td></tr>
    </table>
  </form>

  <table v-if="!category" class="forumline">
    <tr><th>Dział</th><th class="center">Tematy</th></tr>
    <tr v-for="c in categories" :key="c.name">
      <td class="row1">
        <span class="folder">📁</span>
        <a href="#" class="forumlink" @click.prevent="category = c.name">{{ c.name }}</a>
        <div class="gensmall muted">{{ c.description }}</div>
      </td>
      <td class="row2 center count">{{ loading ? '…' : threads.filter((t) => t.category === c.name).length }}</td>
    </tr>
  </table>

  <table class="forumline">
    <tr>
      <th colspan="2">{{ category ? 'Tematy' : 'Wszystkie tematy' }}</th>
      <th class="center">Odpowiedzi</th>
      <th class="center">Autor</th>
      <th class="center">Ostatni post</th>
    </tr>
    <tr>
      <td colspan="5" class="cat">
        <div class="filters">
          <input v-model="search" type="search" placeholder="Szukaj w tematach i postach…" />
          <label v-if="auth.isLoggedIn" class="check"><input v-model="mine" type="checkbox" /> tylko moje tematy</label>
        </div>
      </td>
    </tr>
    <tr v-if="loading"><td colspan="5" class="row1 center muted">Wczytywanie…</td></tr>
    <template v-else>
      <tr v-for="t in threads" :key="t.id">
        <td class="row1 icon center" :title="isNew(t) ? 'Nowe posty' : 'Brak nowych postów'">
          {{ isHot(t) ? '🔥' : isNew(t) ? '📂' : '📁' }}
        </td>
        <td class="row1">
          <span v-if="!category" class="badge">{{ t.category }}</span>
          <RouterLink :to="`/forum/${t.id}`" class="topictitle">{{ t.title }}</RouterLink>
          <span v-if="isNew(t)" class="new-flag">nowy</span>
        </td>
        <td class="row2 center">{{ t.postCount - 1 }}</td>
        <td class="row1 center"><span class="author">{{ t.authorName }}</span></td>
        <td class="row2 center gensmall">{{ forumDate(t.lastActivityAt) }}</td>
      </tr>
      <tr v-if="!threads.length"><td colspan="5" class="row1 center muted">Nie ma tu jeszcze żadnych tematów.</td></tr>
    </template>
  </table>
  <p v-if="error" class="error">{{ error }}</p>

  <table class="forumline legend">
    <tr>
      <td class="row2 gensmall">
        📂 Nowe posty &nbsp; 📁 Brak nowych postów &nbsp; 🔥 Gorący temat (10+ postów)
      </td>
    </tr>
  </table>
</template>

<style scoped>
.toolbar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.toolbar h1 { margin: 0; }
.new-topic { border: 0; background: none; }
.label-cell { width: 130px; }
.folder { font-size: 18px; float: left; margin-right: 8px; }
.forumlink { font-weight: bold; font-size: 13px; }
.count { width: 90px; font-weight: bold; }
.icon { width: 34px; font-size: 16px; vertical-align: middle; }
.topictitle { font-weight: bold; margin-left: 4px; }
.new-flag { margin-left: 6px; font-size: 9px; font-weight: bold; color: #fff; background: #c0392b; padding: 0 3px; text-transform: uppercase; }
.author { font-weight: bold; color: var(--olive-dark); }
.filters { display: flex; gap: 12px; align-items: center; }
.filters input[type='search'] { margin: 0; max-width: 360px; }
.filters .check { margin: 0; white-space: nowrap; }
.legend { margin-top: -4px; }
td { vertical-align: middle !important; }
</style>
