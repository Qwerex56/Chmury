"""Testy endpointów bez sieci: Open-Meteo i serwis Mapa podmienione, cache map w katalogu tymczasowym."""

import base64
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import history, main, store
from app.history import PastFinding
from app.store import Busy, PredictionStore, WeatherStore

TODAY = date(2026, 8, 20)
FINDINGS = [PastFinding("kurka", 52.3, 20.5, date(2026, 8, 1)) for _ in range(5)] + [
    PastFinding("kania", 50.5, 20.5, date(2026, 10, 1))
]


def _fill_weather(ws: WeatherStore, start: date, end: date) -> None:
    n = len(ws.nodes)
    for d in store._days(start, end):
        ws._memory[d] = {"temps": [14.0] * n, "rains": [3.0] * n, "fetched_at": 1e12, "final": True}


@pytest.fixture
def stores(monkeypatch, tmp_path):
    ws = WeatherStore(tmp_path)
    ps = PredictionStore(ws, tmp_path)
    calls = {"ensure": 0}

    async def ensure(start, end, *, patient=False, budget_s=40.0):
        calls["ensure"] += 1
        _fill_weather(ws, start, end)

    async def findings(south, west, north, east):
        return list(FINDINGS)

    monkeypatch.setattr(ws, "ensure", ensure)
    monkeypatch.setattr(history, "get_findings", findings)
    monkeypatch.setattr(main, "weather_store", ws)
    monkeypatch.setattr(main, "predictions", ps)
    monkeypatch.setattr(main, "_today", lambda: TODAY)
    return ws, ps, calls, tmp_path


@pytest.fixture
def client(stores):
    return TestClient(main.app)


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_grid_miss_computes_once_then_serves_from_cache(client, stores):
    ws, ps, calls, root = stores
    first = client.get("/grid", params={"day": "2026-08-15"})
    second = client.get("/grid", params={"day": "2026-08-15"})

    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    assert (ps.stats["hits"], ps.stats["misses"]) == (1, 1)
    assert calls["ensure"] == 2  # okno dnia + pogoda na zapas w tle
    assert (root / "grids" / "2026-08-15.json").exists()
    cells = base64.b64decode(first.json()["cells"])
    inside = [v for v in cells if v != store.OUTSIDE]
    assert 12_000 < len(inside) < 13_200 and max(inside) > min(inside)
    assert first.json()["findings_used"] == 5  # znalezisko z października nie wchodzi do mapy na 15 sierpnia


def test_cache_survives_restart_without_recomputing(client, stores, monkeypatch):
    ws, ps, calls, root = stores
    client.get("/grid", params={"day": "2026-08-15"})

    restarted = PredictionStore(WeatherStore(root), root)
    monkeypatch.setattr(main, "predictions", restarted)
    assert client.get("/grid", params={"day": "2026-08-15"}).status_code == 200
    assert (restarted.stats["hits"], restarted.stats["misses"]) == (1, 0)


def test_new_findings_change_maps_only_after_the_event_batch(client, stores):
    import asyncio

    ws, ps, calls, root = stores
    for day in ("2026-08-05", "2026-08-15"):
        client.get("/grid", params={"day": day})
    FINDINGS.append(PastFinding("rydz", 51.0, 19.0, date(2026, 8, 10)))
    FINDINGS.append(PastFinding("rydz", 51.0, 19.0, date(2026, 3, 1)))  # za stare, by ważyć
    try:
        client.get("/grid", params={"day": "2026-08-15"})  # przed paczką: dalej mapa z cache
        assert ps.stats["misses"] == 2

        changed = asyncio.run(ps.apply_finding_changes(TODAY, main.allowed))
        assert changed == [date(2026, 8, 15)]  # 5 sierpnia jest sprzed nowego znaleziska
        assert ps.stats["recomputed_after_events"] == 1
        assert client.get("/grid", params={"day": "2026-08-15"}).json()["findings_used"] == 6
        assert ps.stats["misses"] == 3
    finally:
        del FINDINGS[6:]


def test_debouncer_applies_a_burst_of_events_once():
    import asyncio

    from app.events import Debouncer

    applied = []

    async def scenario():
        async def apply():
            applied.append(debouncer.pending)

        debouncer = Debouncer(apply, delay=0.05)
        for _ in range(20):
            debouncer.note("FindingReported")
        assert debouncer.status()["pending_events"] == 20
        await asyncio.sleep(0.1)
        debouncer.note("FindingRemoved")  # po oknie: nowa paczka
        await asyncio.sleep(0.1)
        return debouncer

    debouncer = asyncio.run(scenario())
    assert len(applied) == 2 and debouncer.applied_batches == 2 and debouncer.pending == 0


def test_etag_gives_304_and_final_days_cache_long(client):
    first = client.get("/grid", params={"day": "2026-08-15"})
    assert "max-age=3600" in first.headers["cache-control"]
    again = client.get("/grid", params={"day": "2026-08-15"}, headers={"If-None-Match": first.headers["etag"]})
    assert again.status_code == 304 and again.content == b""


def test_days_outside_the_allowed_range_are_refused(client):
    assert client.get("/grid", params={"day": "2025-08-15"}).status_code == 404  # sprzed sezonu
    assert client.get("/grid", params={"day": "2026-09-30"}).status_code == 404  # za daleko w przyszłość


def test_rate_limited_weather_answers_503_with_retry_after(client, stores, monkeypatch):
    ws, ps, calls, root = stores

    async def busy(*args, **kwargs):
        raise Busy(42)

    monkeypatch.setattr(ws, "ensure", busy)
    response = client.get("/grid", params={"day": "2026-08-16"})
    assert response.status_code == 503 and response.headers["retry-after"] == "42"


def test_grid_days_lists_ranges_and_cached_days(client):
    client.get("/grid", params={"day": "2026-08-15"})
    body = client.get("/grid/days").json()
    assert body["season_from"] == "2026-06-01" and body["season_to"] == "2026-08-20"
    assert body["live_to"] == "2026-08-26" and "2026-08-15" in body["cached"]


def test_forecast_uses_the_cached_weather(client):
    body = client.get("/forecast", params={"lat": 52.3, "lon": 20.5}).json()
    assert body["weather"]["source"] == "open-meteo"
    assert body["history"] == {"available": True, "nearby_findings": 5, "radius_km": 15}
    assert len(body["outlook"]) == 7 and 0.0 <= body["score"] <= 1.0


def test_forecast_validates_coordinates(client):
    assert client.get("/forecast", params={"lat": 120, "lon": 20}).status_code == 422


def test_after_rate_limit_the_store_backs_off_without_calling_the_api(tmp_path):
    import asyncio
    import time

    ws = WeatherStore(tmp_path)
    ws._blocked_until = time.monotonic() + 30
    with pytest.raises(Busy) as busy:
        asyncio.run(ws.ensure(date(2026, 9, 1), date(2026, 9, 14)))  # brak sieci w testach: nie może jej użyć
    assert 0 < busy.value.retry_after <= 30


def test_weather_fetches_whole_14_day_blocks(tmp_path, monkeypatch):
    import asyncio

    ws = WeatherStore(tmp_path)
    fetched = []

    async def fake_fetch(client, url, start, end, patient, deadline):
        fetched.append((start, end))
        for d in store._days(start, end):
            ws._put(d, [1.0] * len(ws.nodes), [1.0] * len(ws.nodes))

    monkeypatch.setattr(ws, "_fetch_range", fake_fetch)
    asyncio.run(ws.ensure(date(2026, 9, 1), date(2026, 9, 1)))
    (start, end), = fetched
    assert (end - start).days == 13 and start <= date(2026, 9, 1) <= end
    asyncio.run(ws.ensure(start, end))  # cały blok już jest: bez kolejnych zapytań
    assert len(fetched) == 1


def test_weather_store_persists_and_never_refetches_final_days(tmp_path):
    ws = WeatherStore(tmp_path)
    ws._put(date(2026, 1, 10), [1.0] * len(ws.nodes), [0.5] * len(ws.nodes))
    reopened = WeatherStore(tmp_path)
    assert reopened._get(date(2026, 1, 10))["final"] is True
    assert reopened._needs(date(2026, 1, 10)) is False
