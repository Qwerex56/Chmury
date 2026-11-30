<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from '../api/client'
import type { Species } from '../api/types'

const months = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI', 'XII']
const currentMonth = new Date().getMonth() + 1
const edibilityLabel: Record<string, string> = { Jadalny: 'jadalny', Niejadalny: 'niejadalny', Trujacy: 'trujący' }

const species = ref<Species[]>([])
const filter = ref<'' | 'Jadalny' | 'Niejadalny' | 'Trujacy'>('')
const onlyInSeason = ref(false)
const error = ref('')
const loading = ref(true)

const visible = computed(() =>
  species.value.filter(
    (s) =>
      (!filter.value || s.edibility === filter.value) &&
      (!onlyInSeason.value || (currentMonth >= s.seasonFrom && currentMonth <= s.seasonTo)),
  ),
)

const inSeason = (s: Species, month: number) => month >= s.seasonFrom && month <= s.seasonTo

onMounted(async () => {
  try {
    species.value = await api<Species[]>('/map/species')
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="head">
    <div>
      <h1>Atlas gatunków</h1>
      <p class="muted">Sezon, jadalność i aktywność społeczności dla każdego gatunku w atlasie.</p>
    </div>
    <div class="filters">
      <select v-model="filter">
        <option value="">Wszystkie</option>
        <option value="Jadalny">Jadalne</option>
        <option value="Niejadalny">Niejadalne</option>
        <option value="Trujacy">Trujące</option>
      </select>
      <label class="check"><input v-model="onlyInSeason" type="checkbox" /> Tylko w sezonie teraz</label>
    </div>
  </div>

  <p v-if="error" class="error">{{ error }}</p>
  <p v-if="loading" class="muted">Ładowanie…</p>

  <div class="grid atlas">
    <article v-for="s in visible" :key="s.id" class="card species" :style="{ borderTopColor: s.color }">
      <header>
        <h2>{{ s.polishName }}</h2>
        <span class="badge" :class="s.edibility.toLowerCase()">{{ edibilityLabel[s.edibility] ?? s.edibility }}</span>
      </header>
      <p class="latin muted">{{ s.latinName }}</p>
      <p class="description">{{ s.description }}</p>
      <div class="season" :title="`Sezon: ${months[s.seasonFrom - 1]}–${months[s.seasonTo - 1]}`">
        <span
          v-for="(m, i) in months"
          :key="m"
          :class="{ on: inSeason(s, i + 1), now: i + 1 === currentMonth }"
          :style="inSeason(s, i + 1) ? { background: s.color } : {}"
          >{{ m }}</span
        >
      </div>
      <p class="small-text muted stats">
        {{ s.findingCount }} znalezisk w atlasie · {{ s.recentFindingCount }} z ostatnich 30 dni
        <template v-if="s.lastFoundAt"> · ostatnio {{ new Date(s.lastFoundAt).toLocaleDateString('pl-PL') }}</template>
      </p>
      <RouterLink :to="{ path: '/mapa', query: { species: s.id } }" class="small-text">Pokaż znaleziska na mapie →</RouterLink>
    </article>
  </div>
  <p v-if="!loading && !visible.length" class="muted">Żaden gatunek nie spełnia kryteriów.</p>
</template>

<style scoped>
.head { display: flex; justify-content: space-between; align-items: flex-end; gap: 1rem; flex-wrap: wrap; margin-bottom: 1rem; }
.filters { display: flex; gap: 1rem; align-items: center; }
.filters select { margin: 0; width: auto; }
.check { display: flex; align-items: center; gap: 0.4rem; margin: 0; }
.check input { width: auto; margin: 0; }
.atlas { grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); }
.species { border-top: 5px solid; display: flex; flex-direction: column; gap: 0.5rem; }
.species header { display: flex; justify-content: space-between; align-items: center; gap: 0.5rem; }
.species h2 { font-size: 1.15rem; margin: 0; }
.latin { font-style: italic; margin: 0; }
.description { margin: 0; font-size: 0.92rem; flex: 1; }
.badge.trujacy { background: #fdecea; color: var(--danger); }
.badge.niejadalny { background: #fff4e0; color: #8a5a00; }
.season { display: grid; grid-template-columns: repeat(12, 1fr); gap: 2px; }
.season span { text-align: center; font-size: 0.65rem; padding: 0.2rem 0; background: #eee6d8; color: var(--muted); border-radius: 3px; }
.season span.on { color: #fff; font-weight: 600; }
.season span.now { outline: 2px solid var(--ink); outline-offset: -2px; }
.stats { margin: 0; }
</style>
