"""
Pamięć podręczna "najpierw cache" dla wszystkiego, co dotyczy mapy. Dysk (wolumen Dockera) jest tańszy niż
zapytania do Open-Meteo i obliczenia, więc trzymamy tam możliwie dużo i czytamy go przy zimnym starcie.

- WeatherStore: pogoda w 240 węzłach siatki, plik na dzień. Dni starsze niż FINAL_AFTER_DAYS są ostateczne
  i nigdy nie są pobierane ponownie; świeższe (oraz prognoza) odświeżamy po godzinie. Brakujące dni
  dociągamy z Open-Meteo z dławieniem; przy chybieniu od razu bierzemy też 14 kolejnych dni na zapas.
- PredictionStore: gotowa mapa na dzień, plik na dzień, z odciskiem znalezisk, z których powstała.
  Model liczy mapę tylko przy chybieniu: brak pliku, zmiana znalezisk sprzed tego dnia albo
  nieostateczna pogoda starsza niż godzina.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import math
import os
import time
from collections import deque
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

import httpx

from . import history, model
from .history import PastFinding
from .poland import CELL_KM, poland_mesh
from .schemas import GridView
from .weather import (
    ARCHIVE_URL,
    OPEN_METEO_URL,
    PAST_DAYS,
    DayWeather,
    WeatherSummary,
    _fill_gaps,
    climatology,
    field_nodes,
)

log = logging.getLogger(__name__)

CACHE_DIR = Path(os.getenv("PREDICTION_CACHE_DIR", "/data/cache"))
SCORE_SCALE = 250  # bajt komórki: 0..250 = szansa 0..1, 255 = poza Polską
OUTSIDE = 255
POLAND_BOX = (48.9, 14.0, 55.0, 24.3)
FINAL_AFTER_DAYS = 5  # po tylu dniach pomiary w Open-Meteo już się nie zmieniają
FRESH_SECONDS = 3600  # nieostateczna pogoda i mapy z nią: ważne godzinę
PREFETCH_AHEAD_DAYS = 14
# Stan znalezisk dla map zmieniają paczki zdarzeń (app/events.py); to tylko siatka bezpieczeństwa,
# gdyby zdarzenie zginęło albo RabbitMQ nie działał.
FINDINGS_MAX_AGE_SECONDS = 6 * 3600
BLOCK_DAYS = 14  # jednostka kosztu Open-Meteo

_CALLS_PER_MINUTE = 500  # limit Open-Meteo to 600/min
_MAX_REQUEST_CALLS = 240


def _days(start: date, end: date) -> list[date]:
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def _read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return None


def _write_json(path: Path, data: dict) -> None:
    """Zapis atomowy (plik tymczasowy + rename): przerwany zapis nigdy nie zostawia połowy pliku."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, path)


def is_final(day: date, real_today: date | None = None) -> bool:
    return day < (real_today or date.today()) - timedelta(days=FINAL_AFTER_DAYS)


class Busy(Exception):
    """Open-Meteo chwilowo nie przyjmie więcej zapytań (limit); spróbuj za retry_after sekund."""

    def __init__(self, retry_after: int = 30) -> None:
        super().__init__(f"spróbuj za {retry_after} s")
        self.retry_after = retry_after


class WeatherStore:
    def __init__(self, root: Path | None = None) -> None:
        self.root = (root or CACHE_DIR) / "weather"
        self.rows, self.cols, self.nodes = field_nodes()
        self._memory: dict[date, dict] = {}
        self._sent: deque[tuple[float, int]] = deque()
        self._lock = asyncio.Lock()
        self._blocked_until = 0.0  # po 429 nie pytamy Open-Meteo aż do tej chwili

    # -- odczyt: pamięć, potem dysk
    def _get(self, day: date) -> dict | None:
        entry = self._memory.get(day)
        if entry is None:
            entry = _read_json(self.root / f"{day.isoformat()}.json")
            if entry is not None:
                self._memory[day] = entry
        return entry

    def _put(self, day: date, temps: list[float], rains: list[float]) -> None:
        entry = {"temps": temps, "rains": rains, "fetched_at": time.time(), "final": is_final(day)}
        self._memory[day] = entry
        _write_json(self.root / f"{day.isoformat()}.json", entry)

    def _needs(self, day: date) -> bool:
        entry = self._get(day)
        if entry is None:
            return True
        return not entry["final"] and time.time() - entry["fetched_at"] > FRESH_SECONDS

    def is_window_final(self, day: date) -> bool:
        return all((e := self._get(d)) is not None and e["final"] for d in _days(day - timedelta(days=PAST_DAYS - 1), day))

    def has_window(self, day: date) -> bool:
        return all(not self._needs(d) for d in _days(day - timedelta(days=PAST_DAYS - 1), day))

    @staticmethod
    def _source(day: date, real_today: date) -> str | None:
        if day > real_today + timedelta(days=15):
            return None
        return OPEN_METEO_URL if day >= real_today - timedelta(days=89) else ARCHIVE_URL

    # -- dociąganie brakujących dni
    async def ensure(self, start: date, end: date, *, patient: bool = False, budget_s: float = 40.0) -> None:
        """Dba, żeby dni [start, end] były w cache. Bez cierpliwości: przy limicie rzuca Busy zamiast czekać
        dłużej niż budget_s (odpowiedź HTTP nie może wisieć, za Cloudflare limit to 100 s)."""
        deadline = None if patient else time.monotonic() + budget_s
        if not patient and time.monotonic() < self._blocked_until:
            raise Busy(math.ceil(self._blocked_until - time.monotonic()))
        try:
            await asyncio.wait_for(self._lock.acquire(), None if patient else budget_s)
        except TimeoutError as exc:
            raise Busy(30) from exc
        try:
            real_today = date.today()
            missing = [d for d in _days(start, end) if self._source(d, real_today) and self._needs(d)]
            # Open-Meteo liczy koszt za każde rozpoczęte 14 dni na punkt: 1 dzień kosztuje tyle co 14.
            # Dlatego dociągamy całe 14-dniowe bloki kalendarzowe, w których czegoś brakuje.
            blocks = sorted({d.toordinal() // BLOCK_DAYS for d in missing})
            to_fetch = sorted(
                {
                    d
                    for b in blocks
                    for d in _days(date.fromordinal(b * BLOCK_DAYS), date.fromordinal(b * BLOCK_DAYS + BLOCK_DAYS - 1))
                    if self._source(d, real_today)
                }
            )
            ranges: list[tuple[date, date, str]] = []
            for d in to_fetch:
                url = self._source(d, real_today)
                if ranges and ranges[-1][2] == url and ranges[-1][1] + timedelta(days=1) == d:
                    ranges[-1] = (ranges[-1][0], d, url)
                else:
                    ranges.append((d, d, url))
            async with httpx.AsyncClient(timeout=30.0) as client:
                for s, e, url in ranges:
                    await self._fetch_range(client, url, s, e, patient, deadline)
        finally:
            self._lock.release()

    async def _fetch_range(
        self, client: httpx.AsyncClient, url: str, start: date, end: date, patient: bool, deadline: float | None
    ) -> None:
        n_days = (end - start).days + 1
        weight_per_node = math.ceil(n_days / 14)
        per_request = max(1, _MAX_REQUEST_CALLS // weight_per_node)
        temps = [[math.nan] * len(self.nodes) for _ in range(n_days)]
        rains = [[math.nan] * len(self.nodes) for _ in range(n_days)]
        for first in range(0, len(self.nodes), per_request):
            batch = list(range(first, min(first + per_request, len(self.nodes))))
            items = await self._request(client, url, batch, start, end, weight_per_node * len(batch), patient, deadline)
            for node, item in zip(batch, items):
                daily = item["daily"]
                for i, (t, r) in enumerate(zip(_fill_gaps(daily["temperature_2m_mean"]), _fill_gaps(daily["precipitation_sum"]))):
                    if i < n_days:
                        temps[i][node], rains[i][node] = t, r
        for i, day in enumerate(_days(start, end)):
            self._put(day, temps[i], rains[i])
        log.info("Pogoda pobrana: %s..%s (%d dni)", start, end, n_days)

    async def _throttle(self, weight: int, deadline: float | None) -> None:
        while True:
            now = time.monotonic()
            while self._sent and now - self._sent[0][0] > 60:
                self._sent.popleft()
            if sum(w for _, w in self._sent) + weight <= _CALLS_PER_MINUTE:
                self._sent.append((now, weight))
                return
            wait = max(1.0, 60 - (now - self._sent[0][0]))
            if deadline is not None and now + wait > deadline:
                raise Busy(math.ceil(wait))
            await asyncio.sleep(wait)

    async def _request(
        self, client, url: str, batch: list[int], start: date, end: date, weight: int, patient: bool, deadline: float | None
    ) -> list[dict]:
        params = {
            "latitude": ",".join(f"{self.nodes[i][0]:.2f}" for i in batch),
            "longitude": ",".join(f"{self.nodes[i][1]:.2f}" for i in batch),
            "daily": "temperature_2m_mean,precipitation_sum",
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "timezone": "Europe/Warsaw",
        }
        for attempt in range(6 if patient else 1):
            await self._throttle(weight, deadline)
            response = await client.get(url, params=params)
            if response.status_code == 429:
                self._blocked_until = time.monotonic() + 65
                if not patient or attempt == 5:
                    raise Busy(65)
                log.info("Open-Meteo: limit zapytań, czekam 65 s")
                await asyncio.sleep(65)
                continue
            response.raise_for_status()
            body = response.json()
            return body if isinstance(body, list) else [body]
        raise Busy(60)

    def day_weather(self, day: date) -> DayWeather:
        """Pogoda na dzień w węzłach: temperatura z 7 dni, opady z 14; brak danych w oknie = klimatologia."""
        window = [self._get(d) for d in _days(day - timedelta(days=PAST_DAYS - 1), day)]
        if any(w is None for w in window):
            fallback = climatology(day.month)
            return DayWeather([[fallback] * self.cols for _ in range(self.rows)], fallback.source)
        grid: list[list[WeatherSummary]] = []
        for r in range(self.rows):
            line = []
            for c in range(self.cols):
                node = r * self.cols + c
                temps = [w["temps"][node] for w in window[-7:]]
                rains = [w["rains"][node] for w in window]
                if any(v is None or (isinstance(v, float) and math.isnan(v)) for v in temps + rains):
                    line.append(climatology(day.month))
                else:
                    line.append(WeatherSummary(sum(temps) / len(temps), sum(rains), "open-meteo"))
            grid.append(line)
        return DayWeather(grid, "open-meteo")


# --- mapy ---------------------------------------------------------------------------------------------


def relevant_findings(findings: list[PastFinding] | None, as_of: date) -> list[PastFinding] | None:
    if findings is None:
        return None
    # Tylko znaleziska sprzed tego dnia, które jeszcze ważą (połowa wagi co tydzień): zmiana starszych
    # niczego nie zmienia na mapie, więc nie unieważnia też cache.
    return [
        f
        for f in findings
        if f.found_on is None or (f.found_on <= as_of and model.recency_weight(f.found_on, as_of) >= model.RECENCY_CUTOFF)
    ]


def fingerprint(findings: list[PastFinding] | None) -> str:
    """Odcisk znalezisk, z których liczymy mapę: inna lista = inna mapa, ta sama = mapa z cache."""
    if findings is None:
        return f"brak-{model.MODEL_VERSION}"
    digest = hashlib.sha1(model.MODEL_VERSION.encode())
    for f in sorted(findings, key=lambda f: (f.found_on or date.min, f.latitude, f.longitude, f.species_id)):
        digest.update(f"{f.species_id}|{f.latitude:.5f}|{f.longitude:.5f}|{f.found_on}\n".encode())
    return digest.hexdigest()[:16]


def compute_grid(day: date, today: date, weather: DayWeather, findings: list[PastFinding] | None) -> GridView:
    """Mapa na dzień. Dzień z przeszłości liczymy "na tamten dzień": tylko wcześniejsze znaleziska."""
    mesh = poland_mesh()
    as_of = min(day, today)
    findings = relevant_findings(findings, as_of)
    evidence = model.mesh_evidence(mesh, findings, as_of) if findings else {}

    cells = bytearray([OUTSIDE]) * (mesh.rows * mesh.cols)
    for row, col, lat, lon in mesh.cells():
        score = model.overall_score(day.month, weather.at(lat, lon), evidence.get((row, col)))
        cells[row * mesh.cols + col] = round(min(1.0, max(0.0, score)) * SCORE_SCALE)

    return GridView(
        day=day,
        weather_source=weather.source,
        findings_used=len(findings or []),
        cell_km=CELL_KM,
        south=mesh.south,
        west=mesh.west,
        d_lat=mesh.d_lat,
        d_lon=mesh.d_lon,
        rows=mesh.rows,
        cols=mesh.cols,
        scale=SCORE_SCALE,
        cells=base64.b64encode(bytes(cells)).decode("ascii"),
    )


class PredictionStore:
    def __init__(self, weather: WeatherStore, root: Path | None = None) -> None:
        self.weather = weather
        self.root = (root or CACHE_DIR) / "grids"
        self._memory: dict[date, dict] = {}
        self._computing: dict[date, asyncio.Task] = {}
        self.stats = {"hits": 0, "misses": 0, "recomputed_after_events": 0}
        self._findings: list[PastFinding] | None = None
        self._findings_at = 0.0
        self._ahead: asyncio.Task | None = None

    def _get(self, day: date) -> dict | None:
        entry = self._memory.get(day)
        if entry is None:
            entry = _read_json(self.root / f"{day.isoformat()}.json")
            if entry is not None:
                self._memory[day] = entry
        return entry

    @staticmethod
    def _valid(entry: dict | None, print_: str) -> bool:
        if entry is None or entry["fingerprint"] != print_:
            return False
        return entry["weather_final"] or time.time() - entry["computed_at"] < FRESH_SECONDS

    def cached_days(self) -> list[date]:
        files = self.root.glob("[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9].json") if self.root.exists() else []
        return sorted({date.fromisoformat(p.stem) for p in files} | set(self._memory))

    async def findings(self) -> list[PastFinding] | None:
        """Znaleziska, z których liczymy mapy. Między paczkami zdarzeń stałe, więc nowe znalezisko
        nie unieważnia map od razu."""
        if self._findings is None or time.time() - self._findings_at > FINDINGS_MAX_AGE_SECONDS:
            await self.refresh_findings()
        return self._findings

    async def refresh_findings(self) -> None:
        history.clear_cache()
        fresh = await history.get_findings(*POLAND_BOX)
        if fresh is not None or self._findings is None:  # przy awarii Mapy zostajemy przy poprzednim stanie
            self._findings, self._findings_at = fresh, time.time()

    async def apply_finding_changes(self, today: date, allowed: Callable[[date, date], bool]) -> list[date]:
        """Po paczce zdarzeń: nowy stan znalezisk i przeliczenie tylko tych zapisanych map, które się zmieniły.
        Dni, których nikt jeszcze nie oglądał, dalej liczą się dopiero przy chybieniu."""
        await self.refresh_findings()
        changed = []
        for day in self.cached_days():
            entry = self._get(day)
            if not allowed(day, today) or entry is None:
                continue
            if entry["fingerprint"] != fingerprint(relevant_findings(self._findings, min(day, today))):
                changed.append(day)
        for day in changed:  # po kolei: bez skoku obciążenia CPU
            try:
                await self.get(day, today)
                self.stats["recomputed_after_events"] += 1
            except Busy:
                pass  # pogoda chwilowo niedostępna: dzień przeliczy się przy następnym zapytaniu
        return changed

    async def get(self, day: date, today: date) -> tuple[GridView, dict]:
        """Mapa z cache albo (przy chybieniu) policzona i zapisana. Zwraca też wpis (odcisk, ostateczność)."""
        findings = await self.findings()
        print_ = fingerprint(relevant_findings(findings, min(day, today)))
        entry = self._get(day)
        if self._valid(entry, print_):
            self.stats["hits"] += 1
            return GridView.model_validate(entry["grid"]), entry

        # Jedno liczenie na dzień naraz: równoległe chybienia czekają na ten sam wynik.
        task = self._computing.get(day)
        if task is None:
            task = asyncio.create_task(self._compute(day, today, findings, print_))
            self._computing[day] = task
            task.add_done_callback(lambda _: self._computing.pop(day, None))
        return await asyncio.shield(task)

    def _lookahead(self, day: date) -> None:
        """W tle, jeśli limit pozwala: pogoda na kolejne 14 dni, żeby przewijanie dalej nie czekało."""
        if self._ahead is not None and not self._ahead.done():
            return

        async def run() -> None:
            try:
                await self.weather.ensure(day + timedelta(days=1), day + timedelta(days=PREFETCH_AHEAD_DAYS), budget_s=5)
            except Exception as exc:  # zapas jest tylko "przy okazji"
                log.info("Pogoda na zapas pominięta: %s", exc)

        self._ahead = asyncio.create_task(run())

    async def _compute(self, day: date, today: date, findings, print_: str) -> tuple[GridView, dict]:
        self.stats["misses"] += 1
        await self.weather.ensure(day - timedelta(days=PAST_DAYS - 1), day)
        self._lookahead(day)
        weather = self.weather.day_weather(day)
        grid = await asyncio.to_thread(compute_grid, day, today, weather, findings)
        entry = {
            "fingerprint": print_,
            "weather_final": self.weather.is_window_final(day),
            "computed_at": time.time(),
            "grid": grid.model_dump(mode="json"),
        }
        if grid.weather_source != "klimatologia" or WeatherStore._source(day, date.today()) is None:
            self._memory[day] = entry
            _write_json(self.root / f"{day.isoformat()}.json", entry)
        return grid, entry
