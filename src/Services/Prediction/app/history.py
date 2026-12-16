"""
Historia znalezisk z serwisu Mapa (GET /findings). Społeczność mówi nam, gdzie grzyby faktycznie rosną:
to najlepszy dostępny sygnał "siedliska". Gdy Mapa jest niedostępna, model działa bez historii.
"""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from datetime import date, datetime

import httpx

log = logging.getLogger(__name__)

MAP_API_URL = os.getenv("MAP_API_URL", "http://localhost:5103").rstrip("/")
HISTORY_DAYS = 730
_CACHE_SECONDS = 120  # prognoza punktu; mapy mają własny stan znalezisk (app/store.py)
MAX_FINDINGS = 2000  # limit serwisu Mapa; najnowsze pierwsze, więc przy nadmiarze odpadają najstarsze


@dataclass(frozen=True)
class PastFinding:
    species_id: str
    latitude: float
    longitude: float
    found_on: date | None = None


def _parse_day(value: str | None) -> date | None:
    try:
        return datetime.fromisoformat(value).date() if value else None
    except ValueError:
        return None


_cache: dict[tuple[float, float, float, float], tuple[float, list[PastFinding] | None]] = {}


async def get_findings(south: float, west: float, north: float, east: float) -> list[PastFinding] | None:
    """Znaleziska z ostatnich 2 lat w prostokącie albo None, gdy Mapa nie odpowiada."""
    key = (round(south, 2), round(west, 2), round(north, 2), round(east, 2))
    cached = _cache.get(key)
    if cached and time.monotonic() - cached[0] < _CACHE_SECONDS:
        return cached[1]

    params = {"south": south, "west": west, "north": north, "east": east, "days": HISTORY_DAYS, "limit": MAX_FINDINGS}
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            response = await client.get(f"{MAP_API_URL}/findings", params=params)
            response.raise_for_status()
            findings = [
                PastFinding(f["speciesId"], f["latitude"], f["longitude"], _parse_day(f.get("foundAt")))
                for f in response.json()
            ]
    except Exception as exc:  # noqa: BLE001 – brak historii to nie błąd prognozy
        log.warning("Serwis Mapa niedostępny (%s), prognoza bez historii znalezisk", exc)
        findings = None

    _cache[key] = (time.monotonic(), findings)
    return findings


def clear_cache() -> None:
    _cache.clear()


def around(lat: float, lon: float, radius_deg: float = 0.2) -> tuple[float, float, float, float]:
    """Prostokąt ~20 km wokół punktu (długość geograficzna szersza, bo stopnie się zwężają)."""
    return lat - radius_deg, lon - radius_deg * 1.6, lat + radius_deg, lon + radius_deg * 1.6
