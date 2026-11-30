"""
Heurystyczny model predykcji. Wynik 0..1 = sezon × wilgotność × temperatura × siedlisko × historia gatunku.

- sezon, wilgotność, temperatura: preferencje gatunku i pogoda z Open-Meteo,
- siedlisko: aktywność znalezisk w okolicy z ostatnich 2 lat (serwis Mapa) połączona z gładkim
  szumem przestrzennym, który udaje zróżnicowanie terenu tam, gdzie nikt jeszcze nie zbierał,
- historia gatunku: bonus, gdy dany gatunek był w okolicy znajdowany.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from .history import PastFinding
from .species import SPECIES, Species
from .weather import WeatherSummary


@dataclass(frozen=True)
class LocalHistory:
    """Znaleziska w okolicy punktu: łącznie i per gatunek."""

    total: int
    by_species: Counter[str]

    @staticmethod
    def of(findings: Iterable[PastFinding]) -> LocalHistory:
        counts = Counter(f.species_id for f in findings)
        return LocalHistory(sum(counts.values()), counts)



def season_factor(species: Species, month: int) -> float:
    if species.season_from <= month <= species.season_to:
        return 1.0
    if month in (species.season_from - 1, species.season_to + 1):
        return 0.3
    return 0.0


def moisture_factor(rain_sum_14d: float, min_rain_mm: float) -> float:
    return max(0.0, min(1.0, rain_sum_14d / (min_rain_mm * 1.6)))


def temperature_factor(mean_temp: float, optimal: float) -> float:
    return math.exp(-((mean_temp - optimal) ** 2) / (2 * 6.0**2))


def terrain_noise(lat: float, lon: float) -> float:
    """Gładki szum 0..1 udający zróżnicowanie terenu (las / pole / miasto)."""
    value = (
        math.sin(lat * 7.3 + lon * 3.1)
        + math.sin(lat * 2.1 - lon * 5.7 + 1.3)
        + 0.5 * math.sin(lat * 17.0 + lon * 13.0)
    )
    return (value + 2.5) / 5.0


def activity_factor(total_findings: float) -> float:
    """0..1: ile znalezisk w okolicy (nasycenie przy ~12)."""
    return 1.0 - math.exp(-total_findings / 6.0)


def habitat_factor(lat: float, lon: float, history: LocalHistory | None = None) -> float:
    """0.15..1. Bez historii sam szum; z historią przeważa aktywność społeczności."""
    noise = terrain_noise(lat, lon)
    if history is None:
        return 0.15 + 0.85 * noise
    return 0.15 + 0.85 * (0.35 * noise + 0.65 * activity_factor(history.total))


def species_history_factor(species: Species, history: LocalHistory | None) -> float:
    """0.75..1.25: gatunek znajdowany w okolicy dostaje premię, nieznajdowany lekką karę."""
    if history is None or history.total == 0:
        return 1.0
    seen = history.by_species.get(species.id, 0)
    return 0.75 + 0.5 * (1.0 - math.exp(-seen / 3.0))


def species_scores(
    lat: float, lon: float, month: int, weather: WeatherSummary, history: LocalHistory | None = None
) -> list[tuple[Species, float]]:
    habitat = habitat_factor(lat, lon, history)
    scores = [
        (
            s,
            min(
                1.0,
                season_factor(s, month)
                * moisture_factor(weather.rain_sum_14d, s.min_rain_mm)
                * temperature_factor(weather.mean_temp_7d, s.optimal_temp)
                * habitat
                * species_history_factor(s, history),
            ),
        )
        for s in SPECIES
    ]
    return sorted(scores, key=lambda item: item[1], reverse=True)


def overall_score(
    lat: float, lon: float, month: int, weather: WeatherSummary, history: LocalHistory | None = None
) -> float:
    """Szansa na jakikolwiek grzyb: średnia z 3 najlepszych gatunków."""
    top = [score for _, score in species_scores(lat, lon, month, weather, history)[:3]]
    return sum(top) / len(top)


def grid_histories(
    findings: list[PastFinding], south: float, west: float, d_lat: float, d_lon: float, size: int
) -> list[list[LocalHistory]]:
    """Historia per komórka siatki: znaleziska w komórce + połowa wagi z 8 sąsiadów."""
    cells: list[list[Counter[str]]] = [[Counter() for _ in range(size)] for _ in range(size)]
    for f in findings:
        row = int((f.latitude - south) / d_lat)
        col = int((f.longitude - west) / d_lon)
        if 0 <= row < size and 0 <= col < size:
            cells[row][col][f.species_id] += 1

    result: list[list[LocalHistory]] = []
    for row in range(size):
        line = []
        for col in range(size):
            counts: Counter[str] = Counter()
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    r, c = row + dr, col + dc
                    if 0 <= r < size and 0 <= c < size:
                        weight = 1.0 if dr == dc == 0 else 0.5
                        for species_id, n in cells[r][c].items():
                            counts[species_id] += n * weight
            line.append(LocalHistory(round(sum(counts.values())), counts))
        result.append(line)
    return result
