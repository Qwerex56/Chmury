export interface UserView {
  id: string
  email: string
  userName: string
  role: string
  createdAt: string
}

export interface AuthToken {
  accessToken: string
  expiresAt: string
  user: UserView
}

export interface Species {
  id: string
  polishName: string
  latinName: string
  edibility: 'Jadalny' | 'Niejadalny' | 'Trujacy'
  seasonFrom: number
  seasonTo: number
  color: string
  description: string
  findingCount: number
  recentFindingCount: number
  lastFoundAt: string | null
}

export interface Finding {
  id: string
  speciesId: string
  speciesName: string
  edibility: string
  color: string
  latitude: number
  longitude: number
  foundAt: string
  note: string | null
  authorId: string
  authorName: string
}

export interface Weather {
  mean_temp_7d: number
  rain_sum_14d: number
  source: string
}

export interface Forecast {
  latitude: number
  longitude: number
  score: number
  weather: Weather
  history: { available: boolean; nearby_findings: number; radius_km: number }
  species: { species_id: string; name: string; probability: number; nearby_findings: number }[]
  outlook: OutlookDay[]
}

export interface OutlookDay {
  day: string
  score: number
  mean_temp_7d: number
  rain_sum_14d: number
}

/** Mapa szans na dzień: siatka ~5 km nad Polską. `cells`: base64, bajt na komórkę wierszami od południa,
 *  0..scale = szansa 0..1, 255 = poza Polską. */
export interface PredictionGrid {
  day: string
  south: number
  west: number
  d_lat: number
  d_lon: number
  rows: number
  cols: number
  scale: number
  cells: string
}

export interface GridDays {
  today: string
  live_from: string
  live_to: string
  season_from: string
  season_to: string
  cached: string[]
}

export type ForumCategory = 'Dyskusje' | 'Znaleziska' | 'Pytania' | 'Przepisy'

export interface ThreadSummary {
  id: string
  title: string
  category: ForumCategory
  authorName: string
  postCount: number
  createdAt: string
  lastActivityAt: string
}

export interface Post {
  id: string
  content: string
  authorId: string
  authorName: string
  createdAt: string
  editedAt: string | null
}

export interface Thread {
  id: string
  title: string
  category: ForumCategory
  authorId: string
  authorName: string
  findingId: string | null
  createdAt: string
  posts: Post[]
}
