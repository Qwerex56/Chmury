"""
Siatka ~5 km nad Polską. Komórki mają stały krok w stopniach liczony dla 52°N (5 km × 5 km w środku kraju,
na północy ~4,7 km, na południu ~5,3 km szerokości). Do siatki należą komórki, których środek leży
w uproszczonym obrysie granicy Polski (dokładność rzędu kilku km, bez Helu i wysp).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cache

CELL_KM = 5.0
KM_PER_DEG_LAT = 111.2
REFERENCE_LAT = 52.0

# Obrys granicy (lat, lon), zgodnie z ruchem wskazówek zegara od Świnoujścia.
BORDER: tuple[tuple[float, float], ...] = (
    # wybrzeże Bałtyku
    (53.93, 14.21), (53.93, 14.45), (54.03, 14.77), (54.18, 15.58), (54.43, 16.41), (54.58, 16.86),
    (54.76, 17.55), (54.83, 18.33), (54.79, 18.42), (54.52, 18.55), (54.40, 18.66), (54.36, 19.63),
    # obwód królewiecki
    (54.42, 20.30), (54.45, 21.00), (54.37, 22.00), (54.36, 22.79),
    # Litwa
    (54.10, 23.35), (53.95, 23.51),
    # Białoruś
    (53.50, 23.65), (53.12, 23.88), (52.70, 23.92), (52.40, 23.60), (52.08, 23.65), (51.76, 23.56),
    (51.55, 23.56),
    # Ukraina
    (51.18, 23.80), (50.86, 24.15), (50.60, 24.05), (50.25, 23.58), (49.80, 22.93), (49.55, 22.68),
    (49.00, 22.86), (49.09, 22.56),
    # Słowacja
    (49.40, 21.68), (49.43, 21.00), (49.40, 20.72), (49.41, 20.40), (49.18, 20.09), (49.25, 19.80),
    (49.42, 19.67), (49.57, 19.53), (49.52, 18.85),
    # Czechy
    (49.75, 18.63), (49.92, 18.32), (50.08, 18.05), (50.15, 17.70), (50.32, 17.58), (50.30, 17.30),
    (50.25, 16.95), (50.20, 16.85), (50.15, 16.67), (50.25, 16.40), (50.43, 16.24), (50.66, 16.19),
    (50.75, 15.70), (50.90, 15.33), (50.95, 14.97), (50.87, 14.82),
    # Niemcy (Nysa Łużycka i Odra)
    (51.15, 15.00), (51.50, 14.73), (51.95, 14.73), (52.35, 14.55), (52.59, 14.65), (52.88, 14.20),
    (53.25, 14.45), (53.43, 14.25), (53.75, 14.27),
)


def inside_poland(lat: float, lon: float) -> bool:
    """Ray casting: czy punkt leży w obrysie granicy."""
    inside = False
    j = len(BORDER) - 1
    for i, (lat_i, lon_i) in enumerate(BORDER):
        lat_j, lon_j = BORDER[j]
        if (lat_i > lat) != (lat_j > lat):
            lon_cross = lon_i + (lat - lat_i) * (lon_j - lon_i) / (lat_j - lat_i)
            if lon < lon_cross:
                inside = not inside
        j = i
    return inside


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Odległość w km (rzut równoodległościowy: wystarcza na kilkanaście km)."""
    d_lat = (lat2 - lat1) * KM_PER_DEG_LAT
    d_lon = (lon2 - lon1) * KM_PER_DEG_LAT * math.cos(math.radians((lat1 + lat2) / 2))
    return math.hypot(d_lat, d_lon)


@dataclass(frozen=True)
class Mesh:
    south: float
    west: float
    d_lat: float
    d_lon: float
    rows: int
    cols: int
    inside: tuple[tuple[bool, ...], ...]

    def center(self, row: int, col: int) -> tuple[float, float]:
        return self.south + (row + 0.5) * self.d_lat, self.west + (col + 0.5) * self.d_lon

    def locate(self, lat: float, lon: float) -> tuple[int, int]:
        return int((lat - self.south) // self.d_lat), int((lon - self.west) // self.d_lon)

    @property
    def north(self) -> float:
        return self.south + self.rows * self.d_lat

    @property
    def east(self) -> float:
        return self.west + self.cols * self.d_lon

    def cells(self):
        """(wiersz, kolumna, lat, lon) komórek w Polsce."""
        for row in range(self.rows):
            for col in range(self.cols):
                if self.inside[row][col]:
                    yield row, col, *self.center(row, col)


@cache
def poland_mesh() -> Mesh:
    south, north, west, east = 48.95, 54.90, 14.10, 24.20
    d_lat = CELL_KM / KM_PER_DEG_LAT
    d_lon = CELL_KM / (KM_PER_DEG_LAT * math.cos(math.radians(REFERENCE_LAT)))
    rows = math.ceil((north - south) / d_lat)
    cols = math.ceil((east - west) / d_lon)
    inside = tuple(
        tuple(inside_poland(south + (r + 0.5) * d_lat, west + (c + 0.5) * d_lon) for c in range(cols))
        for r in range(rows)
    )
    return Mesh(south, west, d_lat, d_lon, rows, cols, inside)
