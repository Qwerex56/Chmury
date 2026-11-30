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


class HeatCell(BaseModel):
    south: float
    west: float
    north: float
    east: float
    score: float


class HeatmapView(BaseModel):
    weather: WeatherView
    history_available: bool
    cells: list[HeatCell]
