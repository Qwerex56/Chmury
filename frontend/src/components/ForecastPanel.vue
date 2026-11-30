<script setup lang="ts">
import { computed } from 'vue'
import type { Forecast } from '../api/types'

const props = defineProps<{ forecast: Forecast }>()

const percent = (p: number) => `${Math.round(p * 100)}%`
const weekday = (iso: string) => new Date(iso).toLocaleDateString('pl-PL', { weekday: 'short' })
const best = computed(() =>
  props.forecast.outlook.length ? props.forecast.outlook.reduce((a, b) => (b.score > a.score ? b : a)) : null,
)
</script>

<template>
  <div class="forecast">
    <h3>Prognoza dla punktu</h3>
    <p class="muted small-text">
      {{ forecast.latitude.toFixed(3) }}, {{ forecast.longitude.toFixed(3) }} ·
      {{ forecast.weather.mean_temp_7d.toFixed(1) }}°C (7 dni) ·
      {{ forecast.weather.rain_sum_14d.toFixed(0) }} mm deszczu (14 dni)
      <span class="badge">{{ forecast.weather.source }}</span>
    </p>
    <p class="small-text">
      <template v-if="forecast.history.available">
        {{ forecast.history.nearby_findings }} znalezisk w promieniu {{ forecast.history.radius_km }} km z ostatnich 2 lat
      </template>
      <span v-else class="muted">Historia znalezisk chwilowo niedostępna.</span>
    </p>
    <p><strong>Ogólna szansa dziś: {{ percent(forecast.score) }}</strong></p>
    <ul class="species">
      <li v-for="s in forecast.species.slice(0, 6)" :key="s.species_id">
        <span class="name">
          {{ s.name }}
          <span v-if="s.nearby_findings" class="muted" :title="`${s.nearby_findings} znalezisk w okolicy`">📍{{ s.nearby_findings }}</span>
        </span>
        <span class="bar"><span :style="{ width: percent(s.probability) }" /></span>
        <span class="value">{{ percent(s.probability) }}</span>
      </li>
    </ul>

    <template v-if="forecast.outlook.length">
      <h4>Najbliższe dni</h4>
      <div class="outlook">
        <div
          v-for="d in forecast.outlook"
          :key="d.day"
          class="day"
          :class="{ best: d === best }"
          :title="`${d.mean_temp_7d}°C, ${d.rain_sum_14d} mm deszczu (14 dni)`"
        >
          <span class="column"><span :style="{ height: percent(d.score) }" /></span>
          <span class="small-text">{{ weekday(d.day) }}</span>
          <span class="small-text muted">{{ percent(d.score) }}</span>
        </div>
      </div>
      <p v-if="best && best.score < 0.05" class="small-text muted">
        W najbliższych dniach szanse są bliskie zeru (poza sezonem albo za sucho / za zimno).
      </p>
      <p v-else-if="best" class="small-text muted">
        Najlepszy dzień na grzyby: <strong>{{ new Date(best.day).toLocaleDateString('pl-PL', { weekday: 'long', day: 'numeric', month: 'long' }) }}</strong>
      </p>
    </template>
  </div>
</template>

<style scoped>
h4 { margin: 1rem 0 0.5rem; font-size: 0.9rem; }
.species { list-style: none; padding: 0; margin: 0; display: grid; gap: 0.35rem; }
.species li { display: grid; grid-template-columns: 1fr 80px 40px; gap: 0.5rem; align-items: center; font-size: 0.85rem; }
.bar { height: 8px; background: #eee6d8; border-radius: 4px; overflow: hidden; }
.bar span { display: block; height: 100%; background: linear-gradient(90deg, var(--moss), var(--forest)); }
.value { text-align: right; color: var(--muted); }
.outlook { display: grid; grid-template-columns: repeat(7, 1fr); gap: 0.25rem; }
.day { display: flex; flex-direction: column; align-items: center; gap: 0.15rem; padding: 0.2rem 0; border-radius: 6px; }
.day.best { background: #eef3e8; }
.column { height: 60px; width: 14px; background: #eee6d8; border-radius: 4px; display: flex; align-items: flex-end; overflow: hidden; }
.column span { display: block; width: 100%; background: linear-gradient(0deg, var(--forest), var(--moss)); }
</style>
