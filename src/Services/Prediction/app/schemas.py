from datetime import date

from pydantic import BaseModel


class WeatherView(BaseModel):
    mean_temp_7d: float
    rain_sum_14d: float
    source: str


class SpeciesChance(BaseModel):
    species_id: str
    name: str
    probability: float
    nearby_findings: int


class OutlookDay(BaseModel):
    day: date
    score: float
    mean_temp_7d: float
    rain_sum_14d: float


class HistoryView(BaseModel):
    available: bool
    nearby_findings: int
    radius_km: int


class ForecastView(BaseModel):
    latitude: float
    longitude: float
    score: float
    weather: WeatherView
    history: HistoryView
    species: list[SpeciesChance]
    outlook: list[OutlookDay]


class GridView(BaseModel):
    """Mapa na dzień: siatka ~5 km nad Polską. Komórka (r, c) obejmuje [south + r·d_lat, south + (r+1)·d_lat] ×
    [west + c·d_lon, west + (c+1)·d_lon]. `cells`: base64, bajt na komórkę wierszami od południa,
    0..scale = szansa 0..1, 255 = poza Polską."""

    day: date
    weather_source: str
    findings_used: int
    cell_km: float
    south: float
    west: float
    d_lat: float
    d_lon: float
    rows: int
    cols: int
    scale: int
    cells: str


class GridDays(BaseModel):
    """Dni, dla których jest mapa: "na żywo" (30 dni wstecz + 7 do przodu) i bieżący/ostatni sezon."""

    today: date
    live_from: date
    live_to: date
    season_from: date
    season_to: date
    cached: list[date]
