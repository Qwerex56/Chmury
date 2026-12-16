<script setup lang="ts">
import { computed } from 'vue'
import type { Forecast } from '../api/types'

const props = defineProps<{ forecast: Forecast }>()

const percent = (p: number) => `${Math.round(p * 100)}%`
const weekday = (iso: string) => new Date(iso).toLocaleDateString('pl-PL', { weekday: 'short' })
const best = computed(() =>
  props.forecast.outlook.length ? props.forecast.outlook.reduce((a, b) => (b.score > a.score ? b : a)) : null,
)
const species = computed(() => props.forecast.species.filter((s) => s.probability >= 0.005).slice(0, 6))
</script>

<template>
  <div class="forecast">
    <div class="headline">
      <span class="big">{{ percent(forecast.score) }}</span>
      <span class="gensmall">szansy na grzyby dziś<br /><span class="muted">{{ forecast.weather.mean_temp_7d.toFixed(0) }}°C · {{ forecast.weather.rain_sum_14d.toFixed(0) }} mm deszczu w 2 tyg.</span></span>
    </div>

    <table v-if="species.length" class="species">
      <tr v-for="s in species" :key="s.species_id">
        <td class="name">{{ s.name }}</td>
        <td class="bar"><span :style="{ width: percent(s.probability) }" /></td>
        <td class="value">{{ percent(s.probability) }}</td>
      </tr>
    </table>

    <template v-if="forecast.outlook.length">
      <h4>Najbliższy tydzień</h4>
      <div class="outlook">
        <div v-for="d in forecast.outlook" :key="d.day" class="day" :class="{ best: d === best && d.score >= 0.05 }">
          <span class="column"><span :style="{ height: percent(d.score) }" /></span>
          <span class="gensmall">{{ weekday(d.day) }}</span>
          <span class="gensmall muted">{{ percent(d.score) }}</span>
        </div>
      </div>
      <p v-if="best && best.score >= 0.05" class="gensmall">
        Najlepiej: <b>{{ new Date(best.day).toLocaleDateString('pl-PL', { weekday: 'long', day: 'numeric', month: 'long' }) }}</b>
      </p>
    </template>
  </div>
</template>

<style scoped>
.headline { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
.big { font: bold 26px Georgia, serif; color: var(--cap); }
h4 { margin: 10px 0 4px; font-size: 11px; }
.species { width: 100%; border-collapse: collapse; font-size: 11px; }
.species td { padding: 1px 0; }
.name { width: 55%; }
.bar { padding-right: 6px !important; }
.bar span { display: block; height: 8px; background: linear-gradient(180deg, #a3be6c, #5d7c33); border: 1px solid #3d5520; min-width: 1px; }
.value { width: 36px; text-align: right; color: var(--muted); }
.outlook { display: grid; grid-template-columns: repeat(7, 1fr); gap: 2px; }
.day { display: flex; flex-direction: column; align-items: center; padding: 2px 0; }
.day.best { background: #fff4d6; outline: 1px solid #e5c56a; }
.column { height: 46px; width: 12px; background: #fff; border: 1px solid var(--border-light); display: flex; align-items: flex-end; }
.column span { display: block; width: 100%; background: linear-gradient(0deg, #5d7c33, #a3be6c); }
</style>
