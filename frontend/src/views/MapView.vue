<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import L from 'leaflet'
import { useRoute, useRouter } from 'vue-router'
import { api, ApiError, del, query } from '../api/client'
import type { Finding, Forecast, GridDays, PredictionGrid, Species } from '../api/types'
import { auth } from '../stores/auth'
import ForecastPanel from '../components/ForecastPanel.vue'
import FindingForm from '../components/FindingForm.vue'

const mapElement = ref<HTMLDivElement>()
const map = shallowRef<L.Map>()
const findingsLayer = L.layerGroup()
let pointMarker: L.Marker | null = null
const route = useRoute()
const router = useRouter()

const species = ref<Species[]>([])
const speciesFilter = ref(typeof route.query.species === 'string' ? route.query.species : '')
const days = ref(30)
const mineOnly = ref(false)
const showHeat = ref(true)
const findingsCount = ref(0)

const selected = ref<{ lat: number; lng: number } | null>(null)
const forecast = ref<Forecast | null>(null)
const error = ref('')
const notice = ref('')

// ---------------------------------------------------------------- oś czasu predykcji

type Mode = 'live' | 'season'
const mode = ref<Mode>('live')
const liveDays = ref<string[]>([])
const seasonDays = ref<string[]>([])
const todayIso = ref('')
const dayIndex = ref(0)
const playing = ref(false)
let playTimer: ReturnType<typeof setInterval> | undefined

const timeline = computed(() => (mode.value === 'live' ? liveDays.value : seasonDays.value))
const currentDay = computed(() => timeline.value[dayIndex.value] ?? '')
const seasonYear = computed(() => seasonDays.value[0]?.slice(0, 4) ?? '')
const todayIndex = computed(() => liveDays.value.indexOf(todayIso.value))

const isoDay = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
const parseDay = (iso: string) => new Date(`${iso}T12:00:00`)
const dayLabel = computed(() => {
  if (!currentDay.value) return ''
  const label = parseDay(currentDay.value).toLocaleDateString('pl-PL', { weekday: 'short', day: 'numeric', month: 'long', year: 'numeric' })
  if (mode.value !== 'live') return label
  if (currentDay.value === todayIso.value) return `${label} · dziś`
  return currentDay.value > todayIso.value ? `${label} · prognoza` : label
})

interface LoadedGrid {
  meta: PredictionGrid
  cells: Uint8Array
}
const gridCache = new Map<string, Promise<LoadedGrid>>()
const grid = shallowRef<LoadedGrid | null>(null)
const heatLoading = ref(false)
const preparing = ref(false)

function decode(meta: PredictionGrid): LoadedGrid {
  const raw = atob(meta.cells)
  const cells = new Uint8Array(raw.length)
  for (let i = 0; i < raw.length; i++) cells[i] = raw.charCodeAt(i)
  return { meta, cells }
}

/** Mapy na dzień: serwer odpowiada z cache (liczy tylko przy chybieniu), przeglądarka trzyma je w pamięci i w cache HTTP. */
function fetchGrid(day: string): Promise<LoadedGrid> {
  let pending = gridCache.get(day)
  if (!pending) {
    pending = api<PredictionGrid>(`/prediction/grid?${query({ day })}`).then(decode)
    pending.catch(() => gridCache.delete(day))
    gridCache.set(day, pending)
  }
  return pending
}

/**
 * Dociąga w tle mapy z okna ±7 dni wokół bieżącego (po 2 naraz, od najbliższych). Tylko okno, nie cała oś:
 * model po stronie serwera liczy dni, które ktoś faktycznie ogląda.
 */
const PREFETCH_RADIUS = 7
let prefetchToken = 0
let prefetchTimer: ReturnType<typeof setTimeout> | undefined
function schedulePrefetch() {
  clearTimeout(prefetchTimer)
  prefetchTimer = setTimeout(prefetchAround, 400)
}
async function prefetchAround() {
  const token = ++prefetchToken
  const list = timeline.value
  const center = dayIndex.value
  const order: string[] = []
  for (let d = 1; d <= PREFETCH_RADIUS; d++) {
    for (const i of [center + d, center - d]) if (i >= 0 && i < list.length) order.push(list[i])
  }
  let next = 0
  const worker = async () => {
    while (next < order.length && token === prefetchToken) {
      try {
        await fetchGrid(order[next++])
      } catch (e) {
        if (e instanceof ApiError && e.status === 503) return // serwer zajęty pogodą: nie dokładamy
      }
    }
  }
  await Promise.all([worker(), worker()])
}

let retryTimer: ReturnType<typeof setTimeout> | undefined
async function showDay() {
  if (!showHeat.value || !currentDay.value) {
    heatOverlay?.remove()
    return
  }
  const wanted = currentDay.value
  const wantedMode = mode.value
  heatLoading.value = true
  clearTimeout(retryTimer)
  try {
    const loaded = await fetchGrid(wanted)
    if (wanted !== currentDay.value || wantedMode !== mode.value) return
    grid.value = loaded
    preparing.value = false
    await renderGrid(loaded)
    error.value = ''
  } catch (e) {
    if (e instanceof ApiError && e.status === 503) {
      // Pierwsze otwarcie tego dnia: serwer jeszcze pobiera pogodę. Spróbujemy ponownie sami.
      preparing.value = true
      retryTimer = setTimeout(() => wanted === currentDay.value && showDay(), 10_000)
    } else {
      error.value = `Mapa szans: ${(e as Error).message}`
    }
  } finally {
    heatLoading.value = false
  }
}

function step(delta: number) {
  const n = timeline.value.length
  if (!n) return
  dayIndex.value = Math.min(n - 1, Math.max(0, dayIndex.value + delta))
}

function togglePlay() {
  playing.value = !playing.value
  clearInterval(playTimer)
  if (!playing.value) return
  if (dayIndex.value >= timeline.value.length - 1) dayIndex.value = 0
  playTimer = setInterval(() => {
    if (dayIndex.value >= timeline.value.length - 1) {
      playing.value = false
      clearInterval(playTimer)
    } else {
      dayIndex.value++
    }
  }, 350)
}

function setMode(next: Mode) {
  if (next === mode.value) return
  playing.value = false
  clearInterval(playTimer)
  const previous = currentDay.value
  mode.value = next
  const list = timeline.value
  const sameDay = list.indexOf(previous)
  dayIndex.value = sameDay >= 0 ? sameDay : next === 'live' ? Math.max(0, todayIndex.value) : defaultSeasonIndex()
}

/** Podpisy pod suwakiem: w sezonie początki miesięcy, na żywo co tydzień i "dziś". */
const ticks = computed(() => {
  const list = timeline.value
  const result: { index: number; label: string; today?: boolean }[] = []
  list.forEach((iso, index) => {
    const d = parseDay(iso)
    if (mode.value === 'season') {
      if (d.getDate() === 1) result.push({ index, label: d.toLocaleDateString('pl-PL', { month: 'short' }) })
    } else if (iso === todayIso.value) {
      result.push({ index, label: 'dziś', today: true })
    } else if (Math.abs(index - todayIndex.value) >= 3 && (index - todayIndex.value) % 7 === 0) {
      result.push({ index, label: d.toLocaleDateString('pl-PL', { day: 'numeric', month: 'numeric' }) })
    }
  })
  return result
})
/** Położenie podpisu tak, żeby trafiał pod środek suwaka (kciuk ma ~14 px, krańce są wcięte o połowę). */
const tickPosition = (index: number) => (timeline.value.length > 1 ? (index / (timeline.value.length - 1)) * 100 : 0)

/** Z dowolnego miejsca osi (także z sezonu) na dzisiejszą mapę. */
function goToday() {
  if (todayIndex.value < 0) return
  playing.value = false
  clearInterval(playTimer)
  if (mode.value !== 'live') {
    mode.value = 'live'
    dayIndex.value = todayIndex.value
  } else {
    dayIndex.value = todayIndex.value
  }
}

function defaultSeasonIndex() {
  const mid = seasonDays.value.findIndex((d) => d.endsWith('-09-15'))
  return mid >= 0 ? mid : Math.floor(seasonDays.value.length / 2)
}

function onKey(e: KeyboardEvent) {
  const target = e.target as HTMLElement
  if (['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName) && (target as HTMLInputElement).type !== 'range') return
  if (e.key === 'ArrowLeft') step(-1)
  else if (e.key === 'ArrowRight') step(1)
  else return
  e.preventDefault()
}

function dayList(from: string, to: string) {
  const list: string[] = []
  for (let d = parseDay(from); isoDay(d) <= to; d.setDate(d.getDate() + 1)) list.push(isoDay(d))
  return list
}

async function loadTimeline() {
  try {
    const days = await api<GridDays>('/prediction/grid/days')
    todayIso.value = days.today
    liveDays.value = dayList(days.live_from, days.live_to)
    seasonDays.value = dayList(days.season_from, days.season_to)
  } catch (e) {
    error.value = `Mapa szans: ${(e as Error).message}`
    return
  }

  const requested = typeof route.query.dzien === 'string' ? route.query.dzien : ''
  const month = new Date().getMonth() + 1
  if (requested && liveDays.value.includes(requested)) {
    dayIndex.value = liveDays.value.indexOf(requested)
  } else if (requested && seasonDays.value.includes(requested)) {
    mode.value = 'season'
    dayIndex.value = seasonDays.value.indexOf(requested)
  } else if ((month < 6 || month > 11) && seasonDays.value.length) {
    // Poza sezonem na żywo wszędzie jest blisko zera: zaczynamy od zeszłego sezonu.
    mode.value = 'season'
    dayIndex.value = defaultSeasonIndex()
  } else {
    dayIndex.value = Math.max(0, todayIndex.value)
  }
  await showDay()
}

// ---------------------------------------------------------------- rysowanie siatki

/** Skala sekwencyjna, jeden odcień (pomarańcz → brąz), jaśniej = mniej. Domena 0..HEAT_MAX, wyżej nasycone. */
const HEAT_MAX = 0.6
const HEAT_STOPS: [number, number, number][] = [
  [254, 230, 206],
  [253, 174, 107],
  [244, 114, 48],
  [196, 74, 16],
  [110, 38, 8],
]
function heatRgba(score: number): [number, number, number, number] {
  const t = Math.min(1, Math.max(0, score / HEAT_MAX)) * (HEAT_STOPS.length - 1)
  const i = Math.min(HEAT_STOPS.length - 2, Math.floor(t))
  const f = t - i
  const [r, g, b] = HEAT_STOPS[i].map((c, k) => Math.round(c + (HEAT_STOPS[i + 1][k] - c) * f))
  return [r, g, b, Math.round(255 * (0.3 + 0.5 * (t / (HEAT_STOPS.length - 1))))]
}
const heatLegend = `linear-gradient(90deg, ${[0, 0.25, 0.5, 0.75, 1]
  .map((t) => {
    const [r, g, b, a] = heatRgba(t * HEAT_MAX)
    return `rgba(${r}, ${g}, ${b}, ${a / 255})`
  })
  .join(', ')})`

let lut: Uint8ClampedArray | null = null
let lutScale = 0
function colorTable(scale: number) {
  if (lut && lutScale === scale) return lut
  lut = new Uint8ClampedArray(256 * 4)
  for (let v = 0; v <= scale; v++) lut.set(heatRgba(v / scale), v * 4)
  lutScale = scale
  return lut
}

const mercatorY = (lat: number) => Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360))
const PX_PER_COL = 4
let heatOverlay: L.ImageOverlay | null = null
let overlayUrl = ''
let canvas: HTMLCanvasElement | null = null
let rowSpans: [number, number][] = []

/**
 * Siatka na canvasie w proporcjach Web Mercatora (wiersze po 5 km mają różną wysokość na ekranie),
 * dzięki czemu jeden ImageOverlay pokrywa się z kafelkami mapy przy każdym powiększeniu.
 */
async function renderGrid({ meta: g, cells }: LoadedGrid) {
  const north = g.south + g.rows * g.d_lat
  const east = g.west + g.cols * g.d_lon
  if (!canvas || canvas.width !== g.cols * PX_PER_COL) {
    const scale = PX_PER_COL / ((g.d_lon * Math.PI) / 180)
    const top = mercatorY(north)
    canvas = document.createElement('canvas')
    canvas.width = g.cols * PX_PER_COL
    canvas.height = Math.ceil((top - mercatorY(g.south)) * scale)
    rowSpans = Array.from({ length: g.rows }, (_, row) => [
      Math.round((top - mercatorY(g.south + (row + 1) * g.d_lat)) * scale),
      Math.round((top - mercatorY(g.south + row * g.d_lat)) * scale),
    ])
  }
  const table = colorTable(g.scale)
  const image = new ImageData(canvas.width, canvas.height)
  const px = image.data
  for (let row = 0; row < g.rows; row++) {
    const [y0, y1] = rowSpans[row]
    for (let col = 0; col < g.cols; col++) {
      const v = cells[row * g.cols + col]
      if (v === 255) continue
      const c = v * 4
      for (let y = y0; y < y1; y++) {
        let o = (y * canvas.width + col * PX_PER_COL) * 4
        for (let x = 0; x < PX_PER_COL; x++, o += 4) {
          px[o] = table[c]
          px[o + 1] = table[c + 1]
          px[o + 2] = table[c + 2]
          px[o + 3] = table[c + 3]
        }
      }
    }
  }
  canvas.getContext('2d')!.putImageData(image, 0, 0)
  const blob = await new Promise<Blob | null>((resolve) => canvas!.toBlob(resolve))
  if (!blob) return
  const url = URL.createObjectURL(blob)
  if (heatOverlay) {
    heatOverlay.setUrl(url)
  } else {
    heatOverlay = L.imageOverlay(url, [[g.south, g.west], [north, east]], { interactive: false, className: 'heat-grid' })
  }
  if (overlayUrl) URL.revokeObjectURL(overlayUrl)
  overlayUrl = url
  if (showHeat.value && map.value && !map.value.hasLayer(heatOverlay)) heatOverlay.addTo(map.value)
}

const heatTip = L.tooltip({ direction: 'top', offset: [0, -6], className: 'heat-tip' })
function showHeatTip(e: L.LeafletMouseEvent) {
  const loaded = grid.value
  if (!loaded || !showHeat.value || !map.value) return
  const g = loaded.meta
  const row = Math.floor((e.latlng.lat - g.south) / g.d_lat)
  const col = Math.floor((e.latlng.lng - g.west) / g.d_lon)
  const v = row >= 0 && row < g.rows && col >= 0 && col < g.cols ? loaded.cells[row * g.cols + col] : 255
  if (v === 255) {
    heatTip.remove()
    return
  }
  heatTip.setLatLng(e.latlng).setContent(`${Math.round((v / g.scale) * 100)}%`)
  if (!map.value.hasLayer(heatTip)) heatTip.addTo(map.value)
}

// ---------------------------------------------------------------- znaleziska i punkt

function bbox() {
  const b = map.value!.getBounds()
  return { south: b.getSouth(), west: b.getWest(), north: b.getNorth(), east: b.getEast() }
}

const escapeHtml = (text: string) =>
  text.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!)

async function loadFindings() {
  const params = { ...bbox(), days: days.value, species: speciesFilter.value, mine: mineOnly.value || undefined }
  try {
    const findings = await api<Finding[]>(`/map/findings?${query(params)}`)
    findingsLayer.clearLayers()
    findingsCount.value = findings.length
    for (const f of findings) {
      L.circleMarker([f.latitude, f.longitude], { radius: 6, color: '#fff', weight: 1.5, fillColor: f.color, fillOpacity: 0.95 })
        .bindPopup(() => popupFor(f))
        .addTo(findingsLayer)
    }
  } catch (e) {
    error.value = `Znaleziska: ${(e as Error).message}`
  }
}

/** Popup znaleziska: opis, link do tematu na forum i usuwanie (autor / moderator). */
function popupFor(f: Finding) {
  const element = document.createElement('div')
  element.innerHTML =
    `<strong>${escapeHtml(f.speciesName)}</strong><br>${new Date(f.foundAt).toLocaleDateString('pl-PL')} · ${escapeHtml(f.authorName)}` +
    (f.note ? `<br><em>${escapeHtml(f.note)}</em>` : '')

  const actions = document.createElement('div')
  if (f.authorId !== '00000000-0000-0000-0000-000000000000') {
    const discuss = document.createElement('button')
    discuss.textContent = 'Temat na forum'
    discuss.onclick = () => openThread(f.id)
    actions.append(discuss)
  }
  if (auth.canManage(f.authorId)) {
    const remove = document.createElement('button')
    remove.textContent = 'Usuń'
    remove.className = 'danger'
    remove.onclick = () => removeFinding(f)
    actions.append(remove)
  }
  element.append(actions)
  return element
}

async function openThread(findingId: string) {
  try {
    const { id } = await api<{ id: string }>(`/forum/threads/by-finding/${findingId}`)
    router.push(`/forum/${id}`)
  } catch {
    notice.value = 'Temat dla tego znaleziska jeszcze nie powstał albo został usunięty.'
  }
}

async function removeFinding(f: Finding) {
  if (!confirm(`Usunąć znalezisko „${f.speciesName}”?`)) return
  try {
    await del(`/map/findings/${f.id}`)
    map.value?.closePopup()
    await loadFindings()
  } catch (e) {
    error.value = `Znaleziska: ${(e as Error).message}`
  }
}

/** Link z forum/profilu: ?finding=<id> centruje mapę na znalezisku i otwiera popup. */
async function focusFinding(id: string) {
  try {
    const f = await api<Finding>(`/map/findings/${id}`)
    days.value = 365
    map.value!.setView([f.latitude, f.longitude], 12)
    L.popup().setLatLng([f.latitude, f.longitude]).setContent(popupFor(f)).openOn(map.value!)
  } catch {
    notice.value = 'To znalezisko zostało usunięte z mapy.'
  }
}

async function selectPoint(lat: number, lng: number) {
  selected.value = { lat, lng }
  pointMarker?.remove()
  pointMarker = L.marker([lat, lng]).addTo(map.value!)
  forecast.value = null
  try {
    forecast.value = await api<Forecast>(`/prediction/forecast?${query({ lat, lon: lng })}`)
  } catch (e) {
    error.value = `Prognoza: ${(e as Error).message}`
  }
}

onMounted(async () => {
  L.Icon.Default.mergeOptions({
    iconUrl: new URL('leaflet/dist/images/marker-icon.png', import.meta.url).href,
    iconRetinaUrl: new URL('leaflet/dist/images/marker-icon-2x.png', import.meta.url).href,
    shadowUrl: new URL('leaflet/dist/images/marker-shadow.png', import.meta.url).href,
  })

  map.value = L.map(mapElement.value!, { zoomControl: true }).setView([52.0, 19.4], 6)
  L.tileLayer('/tiles/{z}/{x}/{y}.png', { maxZoom: 18, attribution: '&copy; OpenStreetMap' }).addTo(map.value)
  findingsLayer.addTo(map.value)
  map.value.on('moveend', loadFindings)
  map.value.on('click', (e: L.LeafletMouseEvent) => selectPoint(e.latlng.lat, e.latlng.lng))
  map.value.on('mousemove', showHeatTip)
  map.value.on('mouseout', () => heatTip.remove())
  window.addEventListener('keydown', onKey)

  try {
    species.value = await api<Species[]>('/map/species')
  } catch (e) {
    error.value = `Atlas: ${(e as Error).message}`
  }
  if (typeof route.query.finding === 'string') await focusFinding(route.query.finding)
  loadFindings()
  loadTimeline()
})

onBeforeUnmount(() => {
  clearInterval(playTimer)
  clearTimeout(prefetchTimer)
  clearTimeout(retryTimer)
  prefetchToken++
  window.removeEventListener('keydown', onKey)
  if (overlayUrl) URL.revokeObjectURL(overlayUrl)
  map.value?.remove()
})

watch([speciesFilter, days, mineOnly], loadFindings)
watch(showHeat, (on) => {
  if (on) showDay()
  else {
    heatOverlay?.remove()
    heatTip.remove()
  }
})
watch(currentDay, (day) => {
  showDay()
  schedulePrefetch()
  if (day) router.replace({ query: { ...route.query, dzien: day } })
})
</script>

<template>
  <div class="layout">
    <aside class="side">
      <table class="forumline">
        <tr><th>Mapa grzybów</th></tr>
        <tr>
          <td class="row1">
            <label>
              Gatunek
              <select v-model="speciesFilter">
                <option value="">Wszystkie</option>
                <option v-for="s in species" :key="s.id" :value="s.id">{{ s.polishName }}</option>
              </select>
            </label>
            <label>
              Znaleziska z okresu
              <select v-model.number="days">
                <option :value="7">ostatnie 7 dni</option>
                <option :value="30">ostatnie 30 dni</option>
                <option :value="365">ostatni rok</option>
              </select>
            </label>
            <label class="check"><input v-model="showHeat" type="checkbox" /> pokaż szanse na grzyby</label>
            <label v-if="auth.isLoggedIn" class="check"><input v-model="mineOnly" type="checkbox" /> tylko moje znaleziska</label>
            <div class="gensmall muted">{{ findingsCount }} znalezisk w widoku</div>
            <p v-if="error" class="error gensmall">{{ error }}</p>
            <p v-if="notice" class="notice gensmall">{{ notice }}</p>
          </td>
        </tr>
      </table>

      <table class="forumline">
        <tr><th>Wybrane miejsce</th></tr>
        <tr>
          <td class="row1">
            <p v-if="!selected" class="gensmall muted">Kliknij w mapę, żeby zobaczyć prognozę dla miejsca albo dodać znalezisko.</p>
            <ForecastPanel v-if="forecast" :forecast="forecast" />
            <template v-if="selected">
              <hr />
              <FindingForm
                v-if="auth.isLoggedIn && species.length"
                :key="`${selected.lat},${selected.lng}`"
                :latitude="selected.lat"
                :longitude="selected.lng"
                :species="species"
                @saved="loadFindings"
              />
              <p v-else class="gensmall"><RouterLink to="/logowanie">Zaloguj się</RouterLink>, żeby dodać tu znalezisko.</p>
            </template>
          </td>
        </tr>
      </table>

      <table class="forumline">
        <tr><th>Gatunki</th></tr>
        <tr>
          <td class="row1 species-legend">
            <div v-for="s in species" :key="s.id">
              <span class="dot" :style="{ background: s.color }" />
              {{ s.polishName }}
              <span v-if="s.edibility === 'Trujacy'" class="badge poison">trujący</span>
            </div>
          </td>
        </tr>
      </table>
    </aside>

    <div class="map-col">
      <div class="scrubber" :class="{ off: !showHeat }">
        <div class="modes">
          <button :class="{ active: mode === 'live' }" :disabled="!liveDays.length" @click="setMode('live')">Ostatnie dni</button>
          <button :class="{ active: mode === 'season' }" :disabled="!seasonDays.length" @click="setMode('season')">
            Sezon {{ seasonYear }}
          </button>
        </div>
        <div class="controls">
          <button title="Pierwszy dzień" @click="dayIndex = 0">⏮</button>
          <button title="Dzień wcześniej (←)" @click="step(-1)">◀</button>
          <button class="play" :title="playing ? 'Pauza' : 'Odtwórz'" @click="togglePlay">{{ playing ? '⏸' : '▶' }}</button>
          <button title="Dzień później (→)" @click="step(1)">▶</button>
          <button title="Ostatni dzień" @click="dayIndex = timeline.length - 1">⏭</button>
          <button
            class="today-button"
            :class="{ active: mode === 'live' && dayIndex === todayIndex }"
            :disabled="todayIndex < 0"
            title="Wróć do dzisiejszego dnia"
            @click="goToday"
          >
            📅 Dziś
          </button>
        </div>
        <div class="day">
          <span v-if="preparing" class="preparing">przygotowuję mapę…</span>
          {{ dayLabel }}<span v-if="heatLoading" class="spinner">⌛</span>
        </div>
        <div class="track">
          <input v-model.number="dayIndex" type="range" min="0" :max="Math.max(0, timeline.length - 1)" step="1" aria-label="Dzień" />
          <div class="ticks">
            <span
              v-for="t in ticks"
              :key="t.index"
              class="tick"
              :class="{ today: t.today }"
              :style="{ left: `${tickPosition(t.index)}%` }"
              @click="dayIndex = t.index"
              >{{ t.label }}</span
            >
          </div>
        </div>
      </div>
      <div ref="mapElement" class="map" />
      <div class="map-foot">
        <div class="scale" :style="{ backgroundImage: heatLegend }"><span>0%</span><span>30%</span><span>60%+</span></div>
        <span class="gensmall muted">szansa na grzyby · ← → zmienia dzień</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.layout { display: grid; grid-template-columns: 290px 1fr; gap: 12px; align-items: start; }
.side .forumline { margin-bottom: 10px; }
.map-col { display: flex; flex-direction: column; border: 1px solid var(--border); background: var(--row1); }
.map { height: calc(100vh - 290px); min-height: 480px; border-top: 1px solid var(--border); border-bottom: 1px solid var(--border); }
.scrubber {
  display: grid; grid-template-columns: auto auto 1fr; grid-template-areas: 'modes controls day' 'track track track';
  gap: 4px 10px; align-items: center;
  padding: 5px 8px; background: linear-gradient(180deg, var(--khaki), var(--khaki-dark));
}
.scrubber.off { opacity: 0.5; pointer-events: none; }
.modes, .controls { display: flex; gap: 2px; }
.modes button.active { background: linear-gradient(180deg, #8fb05c, #5d7c33); color: #fff !important; border-color: #3d5520; }
.controls button { padding: 1px 6px; min-width: 24px; }
.controls .play { min-width: 30px; }
.controls .today-button { margin-left: 6px; }
.controls .today-button.active { background: linear-gradient(180deg, #8fb05c, #5d7c33); color: #fff !important; border-color: #3d5520; }
.modes { grid-area: modes; }
.controls { grid-area: controls; }
.day { grid-area: day; font-weight: bold; font-size: 11px; white-space: nowrap; text-align: right; color: var(--olive-dark); overflow: hidden; text-overflow: ellipsis; }
.track { grid-area: track; position: relative; padding: 0 7px 14px; }
.track input { width: calc(100% + 14px); margin: 0 -7px; padding: 0; border: 0; background: none; accent-color: #5d7c33; }
.ticks { position: absolute; left: 7px; right: 7px; bottom: 0; height: 13px; }
.tick {
  position: absolute; transform: translateX(-50%); font-size: 9px; color: var(--muted); cursor: pointer; white-space: nowrap;
  padding-top: 3px; border-left: 1px solid transparent;
}
.tick::before { content: ''; position: absolute; left: 50%; top: -1px; width: 1px; height: 3px; background: var(--muted); }
.tick:hover { color: var(--link-hover); }
.tick.today { color: #c0392b; font-weight: bold; }
.tick.today::before { background: #c0392b; height: 4px; }
.spinner { margin-left: 4px; }
.preparing { font-weight: normal; color: var(--cap); margin-right: 6px; }
.map-foot { display: flex; align-items: center; gap: 12px; padding: 4px 8px; }
.scale {
  display: flex; justify-content: space-between; width: 220px; font-size: 10px; color: var(--muted);
  padding-top: 11px; background-position: top; background-size: 100% 9px; background-repeat: no-repeat; border-top: 1px solid transparent;
}
.species-legend { font-size: 11px; line-height: 1.8; }
.dot { display: inline-block; width: 9px; height: 9px; border: 1px solid rgba(0, 0, 0, 0.3); margin-right: 4px; vertical-align: middle; }
.notice { background: #fff4d6; border: 1px solid #e5c56a; padding: 4px 6px; }
:deep(.heat-grid) { image-rendering: pixelated; }
@media (max-width: 900px) {
  .layout { grid-template-columns: 1fr; }
  .map-col { order: -1; }
  .map { height: 60vh; }
  .scrubber { grid-template-columns: 1fr; grid-template-areas: 'modes' 'controls' 'day' 'track'; }
  .day { text-align: left; }
}
</style>
