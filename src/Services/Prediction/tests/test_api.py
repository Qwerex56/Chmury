"""Testy endpointów bez sieci: pogoda i historia znalezisk podmienione na stałe dane."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import history, main
from app.history import PastFinding
from app.weather import WeatherSummary

WET = WeatherSummary(14.0, 45.0, "test")


@pytest.fixture
def client(monkeypatch):
    async def weather(lat, lon, today=None):
        return WET

    async def outlook(lat, lon, today=None):
        return [(date(2026, 9, 10 + i), WET) for i in range(7)]

    async def findings(south, west, north, east):
        return [PastFinding("kurka", (south + north) / 2, (west + east) / 2) for _ in range(5)]

    monkeypatch.setattr(main, "get_weather", weather)
    monkeypatch.setattr(main, "get_outlook", outlook)
    monkeypatch.setattr(history, "get_findings", findings)
    return TestClient(main.app)


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_forecast_contains_history_and_seven_day_outlook(client):
    body = client.get("/forecast", params={"lat": 52.3, "lon": 20.5}).json()

    assert body["history"] == {"available": True, "nearby_findings": 5, "radius_km": 15}
    assert len(body["outlook"]) == 7
    assert next(s for s in body["species"] if s["species_id"] == "kurka")["nearby_findings"] == 5
    assert 0.0 <= body["score"] <= 1.0


def test_heatmap_returns_size_squared_cells(client):
    body = client.get("/heatmap", params={"south": 50, "west": 18, "north": 51, "east": 19, "size": 5}).json()

    assert body["history_available"] is True
    assert len(body["cells"]) == 25


def test_forecast_validates_coordinates(client):
    assert client.get("/forecast", params={"lat": 120, "lon": 20}).status_code == 422
