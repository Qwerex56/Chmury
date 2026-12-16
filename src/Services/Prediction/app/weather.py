"""
Pogoda: klimatologia, interpolacja pola i wybór API Open-Meteo dla dat (pobieranie i cache: app/store.py):
- daty od ~90 dni wstecz do +15 dni: API prognozy (dla przeszłości zwraca pomiary/analizę),
- starsze: archiwum (ERA5),
- dalsza przyszłość albo awaria API: klimatologia dla Polski.

Do siatki całego kraju pogodę trzyma app/store.py (240 węzłów co ~55 km, interpolowane do komórek 5 km).
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from datetime import date, timedelta


log = logging.getLogger(__name__)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
PAST_DAYS = 14  # opady sumujemy z 14 dni, temperaturę uśredniamy z 7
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
    source: str  # "open-meteo", "open-meteo (archiwum)" albo "klimatologia"


@dataclass(frozen=True)
class DailySeries:
    """Kolejne dni od first_day: średnia temperatura i suma opadów."""

    first_day: date
    temps: list[float]
    rains: list[float]
    source: str = "open-meteo"

    def summary_for(self, day_index: int) -> WeatherSummary:
        temps = self.temps[max(0, day_index - 6): day_index + 1]
        rains = self.rains[max(0, day_index - 13): day_index + 1]
        return WeatherSummary(sum(temps) / len(temps), sum(rains), self.source)

    def summary_on(self, day: date) -> WeatherSummary | None:
        index = (day - self.first_day).days
        return self.summary_for(index) if 0 <= index < len(self.temps) else None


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


def source_for(start: date, end: date, real_today: date | None = None) -> tuple[str, str] | None:
    """Które API ma dane dla okna [start, end]; None = żadne (klimatologia)."""
    real_today = real_today or date.today()  # prawdziwa data: od niej zależy, co Open-Meteo ma
    if end > real_today + timedelta(days=15):
        return None
    if start >= real_today - timedelta(days=90):
        return OPEN_METEO_URL, "open-meteo"
    if end <= real_today - timedelta(days=6):
        return ARCHIVE_URL, "open-meteo (archiwum)"
    return None


# --- pole pogody nad Polską ---------------------------------------------------------------------------

FIELD_SOUTH, FIELD_NORTH = 48.5, 55.5
FIELD_WEST, FIELD_EAST = 13.5, 24.75
FIELD_STEP_LAT, FIELD_STEP_LON = 0.5, 0.75


@dataclass(frozen=True)
class DayWeather:
    """Podsumowania pogody na jeden dzień w węzłach rzadkiej siatki."""

    grid: list[list[WeatherSummary]]
    source: str

    def at(self, lat: float, lon: float) -> WeatherSummary:
        """Interpolacja dwuliniowa między węzłami siatki."""
        y = min(max((lat - FIELD_SOUTH) / FIELD_STEP_LAT, 0.0), len(self.grid) - 1.0)
        x = min(max((lon - FIELD_WEST) / FIELD_STEP_LON, 0.0), len(self.grid[0]) - 1.0)
        r0, c0 = min(int(y), len(self.grid) - 2), min(int(x), len(self.grid[0]) - 2)
        fy, fx = y - r0, x - c0
        corners = (
            (self.grid[r0][c0], (1 - fy) * (1 - fx)),
            (self.grid[r0][c0 + 1], (1 - fy) * fx),
            (self.grid[r0 + 1][c0], fy * (1 - fx)),
            (self.grid[r0 + 1][c0 + 1], fy * fx),
        )
        return WeatherSummary(
            sum(w.mean_temp_7d * k for w, k in corners),
            sum(w.rain_sum_14d * k for w, k in corners),
            self.source,
        )


def field_nodes() -> tuple[int, int, list[tuple[float, float]]]:
    rows = math.floor((FIELD_NORTH - FIELD_SOUTH) / FIELD_STEP_LAT) + 1
    cols = math.floor((FIELD_EAST - FIELD_WEST) / FIELD_STEP_LON) + 1
    nodes = [(FIELD_SOUTH + r * FIELD_STEP_LAT, FIELD_WEST + c * FIELD_STEP_LON) for r in range(rows) for c in range(cols)]
    return rows, cols, nodes
