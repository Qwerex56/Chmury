"""
Pogoda z Open-Meteo (bez klucza API): 14 dni wstecz + 7 dni prognozy w jednym zapytaniu.
Gdy API jest niedostępne, używamy klimatologii dla Polski.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import date, timedelta

import httpx

log = logging.getLogger(__name__)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
PAST_DAYS = 14
FORECAST_DAYS = 7

# Średnia temperatura i suma opadów z 14 dni dla Polski, wg miesiąca (przybliżenie).
CLIMATE = {
    1: (-1.5, 15.0), 2: (-0.5, 14.0), 3: (3.0, 16.0), 4: (8.5, 18.0),
    5: (13.5, 28.0), 6: (17.0, 33.0), 7: (19.0, 38.0), 8: (18.5, 32.0),
    9: (14.0, 25.0), 10: (9.0, 20.0), 11: (4.0, 20.0), 12: (0.5, 18.0),
}


@dataclass(frozen=True)
class WeatherSummary:
    mean_temp_7d: float
    rain_sum_14d: float
    source: str  # "open-meteo" albo "klimatologia"


@dataclass(frozen=True)
class DailySeries:
    """Dzienne dane od (dziś - 14) do (dziś + 6). Indeks PAST_DAYS to dzisiaj."""

    first_day: date
    temps: list[float]
    rains: list[float]

    def summary_for(self, day_index: int) -> WeatherSummary:
        temps = self.temps[max(0, day_index - 6): day_index + 1]
        rains = self.rains[max(0, day_index - 13): day_index + 1]
        return WeatherSummary(sum(temps) / len(temps), sum(rains), "open-meteo")


_cache: dict[tuple[float, float], tuple[float, DailySeries | None]] = {}
_CACHE_SECONDS = 3600


def climatology(month: int) -> WeatherSummary:
    temp, rain = CLIMATE[month]
    return WeatherSummary(temp, rain, "klimatologia")


def _fill_gaps(values: list[float | None]) -> list[float]:
    """Brakujące wartości (null) zastępujemy poprzednią znaną (albo 0 na początku)."""
    result: list[float] = []
    last = 0.0
    for v in values:
        last = v if v is not None else last
        result.append(last)
    return result


async def _get_series(lat: float, lon: float, today: date) -> DailySeries | None:
    key = (round(lat, 1), round(lon, 1))
    cached = _cache.get(key)
    if cached and time.monotonic() - cached[0] < _CACHE_SECONDS:
        return cached[1]

    params = {
        "latitude": key[0],
        "longitude": key[1],
        "daily": "temperature_2m_mean,precipitation_sum",
        "past_days": PAST_DAYS,
        "forecast_days": FORECAST_DAYS,
        "timezone": "Europe/Warsaw",
    }
    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            response = await client.get(OPEN_METEO_URL, params=params)
            response.raise_for_status()
            daily = response.json()["daily"]
        series: DailySeries | None = DailySeries(
            date.fromisoformat(daily["time"][0]),
            _fill_gaps(daily["temperature_2m_mean"]),
            _fill_gaps(daily["precipitation_sum"]),
        )
    except Exception as exc:  # noqa: BLE001 – każda awaria API = fallback
        log.warning("Open-Meteo niedostępne (%s), używam klimatologii", exc)
        series = None

    _cache[key] = (time.monotonic(), series)
    return series


async def get_weather(lat: float, lon: float, today: date | None = None) -> WeatherSummary:
    """Pogoda "na dziś": średnia temperatura z 7 dni i suma opadów z 14 dni."""
    today = today or date.today()
    series = await _get_series(lat, lon, today)
    if series is None:
        return climatology(today.month)
    return series.summary_for(min(PAST_DAYS, len(series.temps) - 1))


async def get_outlook(lat: float, lon: float, today: date | None = None) -> list[tuple[date, WeatherSummary]]:
    """Pogoda dla dziś i kolejnych dni prognozy (okna kroczące liczone na każdy dzień)."""
    today = today or date.today()
    series = await _get_series(lat, lon, today)
    if series is None:
        return [(today + timedelta(days=i), climatology((today + timedelta(days=i)).month)) for i in range(FORECAST_DAYS)]
    return [
        (series.first_day + timedelta(days=i), series.summary_for(i))
        for i in range(PAST_DAYS, len(series.temps))
    ]
