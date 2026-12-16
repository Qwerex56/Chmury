<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from '../api/client'
import type { Finding, Species, ThreadSummary } from '../api/types'
import { forumDate } from '../forum'

const findings = ref<Finding[]>([])
const species = ref<Species[]>([])
const threads = ref<ThreadSummary[]>([])
const loaded = ref(false)

const latestThreads = computed(() =>
  [...threads.value].sort((a, b) => b.lastActivityAt.localeCompare(a.lastActivityAt)).slice(0, 8),
)
const latestFindings = computed(() => [...findings.value].sort((a, b) => b.foundAt.localeCompare(a.foundAt)).slice(0, 6))
const posts = computed(() => threads.value.reduce((sum, t) => sum + t.postCount, 0))
const month = new Date().getMonth() + 1
const inSeason = computed(() => species.value.filter((s) => month >= s.seasonFrom && month <= s.seasonTo))

onMounted(async () => {
  const [f, s, t] = await Promise.allSettled([
    api<Finding[]>('/map/findings?days=30'),
    api<Species[]>('/map/species'),
    api<ThreadSummary[]>('/forum/threads'),
  ])
  if (f.status === 'fulfilled') findings.value = f.value
  if (s.status === 'fulfilled') species.value = s.value
  if (t.status === 'fulfilled') threads.value = t.value
  loaded.value = true
})
</script>

<template>
  <div class="portal">
    <div class="left">
      <table class="forumline">
        <tr><th>Witamy w Atlasie Grzybów!</th></tr>
        <tr>
          <td class="row1 intro">
            <img src="/favicon.svg" alt="" width="48" height="48" />
            <p>
              Miejsce dla wszystkich, którzy o świcie wyciągają kosz z piwnicy. Zaznaczaj swoje znaleziska na
              <RouterLink to="/mapa">mapie</RouterLink>, sprawdzaj, gdzie w tym tygodniu może sypnąć grzybami,
              zaglądaj do <RouterLink to="/atlas">atlasu gatunków</RouterLink> i pisz na
              <RouterLink to="/forum">forum</RouterLink>. Darz grzyb!
            </p>
          </td>
        </tr>
      </table>

      <table class="forumline">
        <tr><th colspan="3">Ostatnio aktywne tematy</th></tr>
        <tr v-if="!loaded"><td class="row1 muted" colspan="3">Wczytywanie…</td></tr>
        <tr v-for="t in latestThreads" :key="t.id">
          <td class="row1"><RouterLink :to="`/forum/${t.id}`" class="topic">{{ t.title }}</RouterLink></td>
          <td class="row2 gensmall nowrap">{{ t.authorName }}</td>
          <td class="row1 gensmall nowrap">{{ forumDate(t.lastActivityAt) }}</td>
        </tr>
        <tr v-if="loaded && !latestThreads.length"><td class="row1 muted" colspan="3">Forum czeka na pierwszy temat.</td></tr>
        <tr><td class="cat gensmall right" colspan="3"><RouterLink to="/forum">Wszystkie tematy »</RouterLink></td></tr>
      </table>

      <table class="forumline">
        <tr><th colspan="3">Świeże znaleziska z mapy</th></tr>
        <tr v-for="f in latestFindings" :key="f.id">
          <td class="row1"><span class="dot" :style="{ background: f.color }" /><b>{{ f.speciesName }}</b></td>
          <td class="row2 gensmall">{{ f.authorName }}</td>
          <td class="row1 gensmall nowrap">
            <RouterLink :to="{ path: '/mapa', query: { finding: f.id } }">{{ new Date(f.foundAt).toLocaleDateString('pl-PL') }} 📍</RouterLink>
          </td>
        </tr>
        <tr v-if="loaded && !latestFindings.length"><td class="row1 muted" colspan="3">W ostatnim miesiącu nikt nic nie znalazł. Czas na spacer?</td></tr>
      </table>
    </div>

    <div class="right">
      <table class="forumline">
        <tr><th>Statystyki</th></tr>
        <tr>
          <td class="row1 gensmall stats">
            Tematów na forum: <b>{{ threads.length }}</b><br />
            Postów: <b>{{ posts }}</b><br />
            Znalezisk z 30 dni: <b>{{ findings.length }}</b><br />
            Gatunków w atlasie: <b>{{ species.length }}</b>
          </td>
        </tr>
      </table>

      <table class="forumline">
        <tr><th>Teraz w sezonie</th></tr>
        <tr>
          <td class="row1 gensmall">
            <template v-if="inSeason.length">
              <div v-for="s in inSeason" :key="s.id" class="season-row">
                <span class="dot" :style="{ background: s.color }" />
                <RouterLink :to="{ path: '/atlas' }">{{ s.polishName }}</RouterLink>
                <span v-if="s.edibility === 'Trujacy'" class="badge poison">trujący</span>
              </div>
            </template>
            <span v-else class="muted">Zima. Grzyby śpią, grzybiarze czyszczą koszyki.</span>
          </td>
        </tr>
      </table>

      <table class="forumline">
        <tr><th>Na skróty</th></tr>
        <tr>
          <td class="row1 shortcuts">
            <RouterLink to="/mapa" class="button">🗺 Mapa grzybów</RouterLink>
            <RouterLink to="/forum" class="button">💬 Forum</RouterLink>
            <RouterLink to="/atlas" class="button">📖 Atlas gatunków</RouterLink>
          </td>
        </tr>
      </table>
    </div>
  </div>
</template>

<style scoped>
.portal { display: grid; grid-template-columns: 1fr 260px; gap: 12px; align-items: start; }
.intro { display: flex; gap: 12px; align-items: flex-start; }
.intro p { margin: 0; font-size: 12px; }
.topic { font-weight: bold; }
.nowrap { white-space: nowrap; width: 1%; }
.right { text-align: left; }
.right .cat, .cat.right { text-align: right; }
.stats { line-height: 1.9; }
.dot { display: inline-block; width: 9px; height: 9px; border: 1px solid rgba(0, 0, 0, 0.3); margin-right: 5px; vertical-align: middle; }
.season-row { padding: 1px 0; }
.shortcuts { display: grid; gap: 6px; }
.shortcuts .button { text-align: left; }
@media (max-width: 800px) { .portal { grid-template-columns: 1fr; } }
</style>
