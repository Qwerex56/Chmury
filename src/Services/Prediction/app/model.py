"""
Model predykcji: ogólna reguła bazowa poprawiana silnie ważonymi obserwacjami użytkowników.

Wynik gatunku 0..1 = sezon × wilgotność × temperatura × siedlisko × premia gatunku.

- Reguła bazowa: sezon gatunku oraz pogoda (temperatura z 7 dni, opady z 14 dni) w danym miejscu.
  Bez obserwacji siedlisko ma stałą, ostrożną wartość BASE_HABITAT: nie wiemy, czy w komórce jest las.
- Obserwacje: każde znalezisko rozkłada „dowód” na okolicę jądrem Gaussa (σ = 5 km, ucięte na 15 km)
  i od dnia znalezienia traci połowę wagi co tydzień (po ~10 tygodniach przestaje się liczyć). Dowód szybko podnosi siedlisko do 1
  (jedno świeże znalezisko w środku komórki: 0,35 → ~0,76; trzy: ~0,97). Siedlisko działa na wszystkie
  gatunki (skoro coś tu rośnie, to jest las), a mnożnik gatunku wyróżnia te faktycznie znajdowane:
  ×1 dla tych, które tu znajdowano, do ×0,55 dla nieznajdowanych (kara rośnie z siłą dowodu, więc
  na skraju zasięgu jądra słaby dowód niczego nie obniża). Wyniki nie nasycają się na 1, ranking gatunków
  zostaje czytelny, a obserwacje nigdy nie obniżają wyniku komórki poniżej reguły bazowej.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date

from .history import PastFinding
from .poland import Mesh, distance_km
from .species import SPECIES, Species
from .weather import WeatherSummary

BASE_HABITAT = 0.35
KERNEL_SIGMA_KM = 5.0
KERNEL_CUTOFF_KM = 15.0
RECENCY_HALF_LIFE_DAYS = 7.0
RECENCY_CUTOFF = 0.001  # słabsze znaleziska (starsze niż ~10 tygodni) pomijamy
# Zmiana zasad modelu unieważnia mapy zapisane w cache (wchodzi do ich odcisku).
MODEL_VERSION = "2-polowa-na-tydzien"
EVIDENCE_SCALE = 1.0  # dowód, przy którym siedlisko pokonuje ~63% drogi od bazy do 1
UNSEEN_SPECIES = 0.55  # mnożnik gatunku nieznajdowanego tam, gdzie inne znajdowano
MIN_EVIDENCE = 0.05  # poniżej: traktujemy komórkę jak bez obserwacji


@dataclass
class Evidence:
    """Ważona suma znalezisk wokół miejsca: łącznie, per gatunek, oraz surowa liczba znalezisk w zasięgu."""

    total: float = 0.0
    by_species: dict[str, float] = field(default_factory=lambda: defaultdict(float))
    count: int = 0
    count_by_species: dict[str, int] = field(default_factory=lambda: defaultdict(int))

    def add(self, species_id: str, weight: float) -> None:
        self.total += weight
        self.by_species[species_id] += weight
        self.count += 1
        self.count_by_species[species_id] += 1

    @property
    def observed(self) -> bool:
        return self.total >= MIN_EVIDENCE


# --- reguła bazowa ------------------------------------------------------------------------------------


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


# --- obserwacje ---------------------------------------------------------------------------------------


def recency_weight(found_on: date | None, today: date) -> float:
    """1 dla dzisiejszego znaleziska, 0,5 sprzed tygodnia, 0,25 sprzed dwóch tygodni."""
    if found_on is None:
        return 1.0
    age = max(0, (today - found_on).days)
    return 0.5 ** (age / RECENCY_HALF_LIFE_DAYS)


def kernel(distance: float) -> float:
    if distance > KERNEL_CUTOFF_KM:
        return 0.0
    return math.exp(-(distance**2) / (2 * KERNEL_SIGMA_KM**2))


def evidence_at(lat: float, lon: float, findings: Iterable[PastFinding], today: date) -> Evidence:
    evidence = Evidence()
    for f in findings:
        weight = recency_weight(f.found_on, today)
        if weight < RECENCY_CUTOFF:
            continue
        k = kernel(distance_km(lat, lon, f.latitude, f.longitude))
        if k > 0:
            evidence.add(f.species_id, k * recency_weight(f.found_on, today))
    return evidence


def mesh_evidence(mesh: Mesh, findings: Iterable[PastFinding], today: date) -> dict[tuple[int, int], Evidence]:
    """Dowód w każdej komórce siatki: każde znalezisko trafia tylko do komórek w zasięgu jądra."""
    reach_rows = math.ceil(KERNEL_CUTOFF_KM / (mesh.d_lat * 111.2)) + 1
    reach_cols = math.ceil(KERNEL_CUTOFF_KM / (mesh.d_lon * 111.2 * math.cos(math.radians(55.0)))) + 1
    cells: dict[tuple[int, int], Evidence] = {}
    for f in findings:
        weight = recency_weight(f.found_on, today)
        if weight < RECENCY_CUTOFF:
            continue
        row0, col0 = mesh.locate(f.latitude, f.longitude)
        for row in range(max(0, row0 - reach_rows), min(mesh.rows, row0 + reach_rows + 1)):
            for col in range(max(0, col0 - reach_cols), min(mesh.cols, col0 + reach_cols + 1)):
                if not mesh.inside[row][col]:
                    continue
                k = kernel(distance_km(*mesh.center(row, col), f.latitude, f.longitude))
                if k > 0:
                    cells.setdefault((row, col), Evidence()).add(f.species_id, k * weight)
    return cells


def habitat_factor(evidence: Evidence | None) -> float:
    """BASE_HABITAT bez obserwacji, rośnie do 1 wraz z dowodem."""
    return BASE_HABITAT + (1.0 - BASE_HABITAT) * evidence_strength(evidence)


def evidence_strength(evidence: Evidence | None) -> float:
    """0..1: jak mocno obserwacje przesłaniają regułę bazową."""
    total = evidence.total if evidence else 0.0
    return 1.0 - math.exp(-total / EVIDENCE_SCALE)


def species_history_factor(species: Species, evidence: Evidence | None) -> float:
    """UNSEEN_SPECIES..1: kara dla gatunku proporcjonalna do siły dowodu i do tego, jak mało go znajdowano."""
    if evidence is None or not evidence.observed:
        return 1.0
    share = evidence.by_species.get(species.id, 0.0) / evidence.total
    return 1.0 - (1.0 - UNSEEN_SPECIES) * evidence_strength(evidence) * (1.0 - share)


# --- wynik --------------------------------------------------------------------------------------------


def species_scores(month: int, weather: WeatherSummary, evidence: Evidence | None = None) -> list[tuple[Species, float]]:
    habitat = habitat_factor(evidence)
    scores = [
        (
            s,
            season_factor(s, month)
            * moisture_factor(weather.rain_sum_14d, s.min_rain_mm)
            * temperature_factor(weather.mean_temp_7d, s.optimal_temp)
            * habitat
            * species_history_factor(s, evidence),
        )
        for s in SPECIES
    ]
    return sorted(scores, key=lambda item: item[1], reverse=True)


def overall_score(month: int, weather: WeatherSummary, evidence: Evidence | None = None) -> float:
    """Szansa na jakikolwiek grzyb: średnia z 3 najlepszych gatunków."""
    top = [score for _, score in species_scores(month, weather, evidence)[:3]]
    return sum(top) / len(top)
