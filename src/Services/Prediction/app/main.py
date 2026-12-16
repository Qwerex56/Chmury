"""Serwis Predykcja: gdzie i jakich grzybów można się spodziewać.

Wszystko, co dotyczy mapy, działa "najpierw cache" (app/store.py, pliki na wolumenie): model liczy mapę
dopiero przy chybieniu dla danego dnia, a pogodę pobiera tylko wtedy, gdy nie ma jej na dysku.
"""

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone

from fastapi import FastAPI, HTTPException, Query, Request, Response

from . import history, model
from .schemas import ForecastView, GridDays, GridView, HistoryView, OutlookDay, SpeciesChance, WeatherView
from .events import Debouncer, FindingEvents
from .store import Busy, PredictionStore, WeatherStore
from .weather import PAST_DAYS, FORECAST_DAYS, climatology

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
weather_store = WeatherStore()
predictions = PredictionStore(weather_store)
LIVE_PAST_DAYS = 30


async def _apply_finding_changes() -> None:
    changed = await predictions.apply_finding_changes(_today(), allowed)
    logging.getLogger(__name__).info("Znaleziska zmieniły %d zapisanych map: %s", len(changed), [str(d) for d in changed])


debouncer = Debouncer(lambda: _apply_finding_changes())
finding_events = FindingEvents(debouncer)


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(finding_events.run()) if os.getenv("FINDING_EVENTS", "1") != "0" else None
    yield
    if task:
        task.cancel()


app = FastAPI(title="Atlas grzybów – Predykcja", version="0.6.0", lifespan=lifespan)


def _today() -> date:
    return date.today()


def season_range(today: date) -> tuple[date, date]:
    """Bieżący sezon (od czerwca), a przed czerwcem zeszłoroczny. Koniec: 30 listopada albo dziś."""
    year = today.year if today >= date(today.year, 6, 1) else today.year - 1
    return date(year, 6, 1), min(date(year, 11, 30), today)


def live_range(today: date) -> tuple[date, date]:
    return today - timedelta(days=LIVE_PAST_DAYS), today + timedelta(days=FORECAST_DAYS - 1)


def allowed(day: date, today: date) -> bool:
    """Ograniczony zakres dni: publiczne zapytania nie mogą wymusić pobierania pogody za dowolne lata."""
    return min(season_range(today)[0], live_range(today)[0]) <= day <= live_range(today)[1]


@app.get("/health")
def health() -> dict:
    return {
        "service": "prediction",
        "status": "ok",
        "time": datetime.now(timezone.utc).isoformat(),
        "model_day": _today().isoformat(),
        "grid_cache": predictions.stats,
        "finding_events": {"connected": finding_events.connected, **debouncer.status()},
    }


@app.get("/forecast", response_model=ForecastView)
async def forecast(
    lat: float = Query(ge=-90, le=90),
    lon: float = Query(ge=-180, le=180),
) -> ForecastView:
    """Prognoza dla punktu z tej samej pogody co mapa (cache na dysku): kliknięcia nie pytają Open-Meteo."""
    today = _today()
    days = [today + timedelta(days=i) for i in range(FORECAST_DAYS)]
    try:
        await weather_store.ensure(today - timedelta(days=PAST_DAYS - 1), days[-1])
    except Busy:
        pass  # bez świeżej pogody liczymy z tego, co jest w cache, a resztę z klimatologii
    outlook_weather = [
        (d, weather_store.day_weather(d).at(lat, lon) if weather_store.has_window(d) else climatology(d.month)) for d in days
    ]
    weather = outlook_weather[0][1]

    past = await history.get_findings(*history.around(lat, lon))
    evidence = model.evidence_at(lat, lon, past, today) if past is not None else None
    scores = model.species_scores(today.month, weather, evidence)

    return ForecastView(
        latitude=lat,
        longitude=lon,
        score=round(model.overall_score(today.month, weather, evidence), 3),
        weather=WeatherView(**weather.__dict__),
        history=HistoryView(
            available=evidence is not None,
            nearby_findings=evidence.count if evidence else 0,
            radius_km=int(model.KERNEL_CUTOFF_KM),
        ),
        species=[
            SpeciesChance(
                species_id=s.id,
                name=s.name,
                probability=round(p, 3),
                nearby_findings=evidence.count_by_species.get(s.id, 0) if evidence else 0,
            )
            for s, p in scores
        ],
        outlook=[
            OutlookDay(
                day=d,
                score=round(model.overall_score(d.month, w, evidence), 3),
                mean_temp_7d=round(w.mean_temp_7d, 1),
                rain_sum_14d=round(w.rain_sum_14d, 1),
            )
            for d, w in outlook_weather
        ],
    )


@app.get("/grid/days", response_model=GridDays)
def grid_days() -> GridDays:
    today = _today()
    live_from, live_to = live_range(today)
    season_from, season_to = season_range(today)
    return GridDays(
        today=today,
        live_from=live_from,
        live_to=live_to,
        season_from=season_from,
        season_to=season_to,
        cached=[d for d in predictions.cached_days() if allowed(d, today)],
    )


@app.get("/grid", response_model=GridView)
async def grid(
    request: Request,
    response: Response,
    day: date | None = Query(default=None, description="Dzień z zakresu /grid/days (domyślnie dziś)"),
):
    """Mapa szans na dzień: z cache, a przy chybieniu liczona (i zapisana) tylko dla tego dnia."""
    today = _today()
    day = day or today
    if not allowed(day, today):
        raise HTTPException(status_code=404, detail="Brak mapy dla tego dnia")
    try:
        grid, entry = await predictions.get(day, today)
    except Busy as busy:
        raise HTTPException(
            status_code=503, detail="Mapa jest właśnie przygotowywana, spróbuj za chwilę",
            headers={"Retry-After": str(busy.retry_after)},
        ) from busy

    etag = f'"{day.isoformat()}-{entry["fingerprint"]}-{int(entry["computed_at"])}"'
    # Dzień z ostateczną pogodą zmienia się tylko po paczce zdarzeń znalezisk (co najwyżej raz na godzinę,
    # wtedy zmienia się też ETag), więc godzina w cache przeglądarki/Cloudflare niczego nie opóźnia bardziej.
    cache = "public, max-age=3600" if entry["weather_final"] else "public, max-age=300"
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers={"ETag": etag, "Cache-Control": cache})
    response.headers["ETag"] = etag
    response.headers["Cache-Control"] = cache
    return grid
