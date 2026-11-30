"""Serwis Predykcja: gdzie i jakich grzybów można się spodziewać."""

from datetime import date, datetime, timezone

from fastapi import FastAPI, Query

from . import history, model
from .schemas import ForecastView, HeatCell, HeatmapView, HistoryView, OutlookDay, SpeciesChance, WeatherView
from .weather import get_outlook, get_weather

app = FastAPI(title="Atlas grzybów – Predykcja", version="0.2.0")


@app.get("/health")
def health() -> dict:
    return {"service": "prediction", "status": "ok", "time": datetime.now(timezone.utc).isoformat()}


@app.get("/forecast", response_model=ForecastView)
async def forecast(
    lat: float = Query(ge=-90, le=90),
    lon: float = Query(ge=-180, le=180),
) -> ForecastView:
    month = date.today().month
    weather = await get_weather(lat, lon)
    past = await history.get_findings(*history.around(lat, lon))
    local = model.LocalHistory.of(past) if past is not None else None

    scores = model.species_scores(lat, lon, month, weather, local)
    outlook = [
        OutlookDay(
            day=day,
            score=round(model.overall_score(lat, lon, day.month, w, local), 3),
            mean_temp_7d=round(w.mean_temp_7d, 1),
            rain_sum_14d=round(w.rain_sum_14d, 1),
        )
        for day, w in await get_outlook(lat, lon)
    ]

    return ForecastView(
        latitude=lat,
        longitude=lon,
        score=round(model.overall_score(lat, lon, month, weather, local), 3),
        weather=WeatherView(**weather.__dict__),
        history=HistoryView(available=local is not None, nearby_findings=local.total if local else 0, radius_km=15),
        species=[
            SpeciesChance(
                species_id=s.id,
                name=s.name,
                probability=round(p, 3),
                nearby_findings=local.by_species.get(s.id, 0) if local else 0,
            )
            for s, p in scores
        ],
        outlook=outlook,
    )


@app.get("/heatmap", response_model=HeatmapView)
async def heatmap(
    south: float = Query(ge=-90, le=90),
    west: float = Query(ge=-180, le=180),
    north: float = Query(ge=-90, le=90),
    east: float = Query(ge=-180, le=180),
    size: int = Query(default=16, ge=4, le=40),
) -> HeatmapView:
    month = date.today().month
    weather = await get_weather((south + north) / 2, (west + east) / 2)
    d_lat = (north - south) / size
    d_lon = (east - west) / size
    past = await history.get_findings(south, west, north, east)
    grid = model.grid_histories(past, south, west, d_lat, d_lon, size) if past is not None else None

    cells = []
    for row in range(size):
        for col in range(size):
            s, w = south + row * d_lat, west + col * d_lon
            local = grid[row][col] if grid is not None else None
            score = model.overall_score(s + d_lat / 2, w + d_lon / 2, month, weather, local)
            cells.append(HeatCell(south=s, west=w, north=s + d_lat, east=w + d_lon, score=round(score, 3)))
    return HeatmapView(weather=WeatherView(**weather.__dict__), history_available=past is not None, cells=cells)
