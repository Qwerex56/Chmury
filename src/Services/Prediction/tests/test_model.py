from datetime import date

from app import model
from app.history import PastFinding
from app.poland import inside_poland, poland_mesh
from app.species import SPECIES
from app import weather
from app.weather import DailySeries, DayWeather, WeatherSummary, climatology

WET_AUTUMN = WeatherSummary(mean_temp_7d=13.0, rain_sum_14d=45.0, source="test")
TODAY = date(2026, 9, 15)


def _findings(species_id: str, n: int, lat: float = 52.3, lon: float = 20.5, found_on: date = TODAY) -> list:
    return [PastFinding(species_id, lat, lon, found_on) for _ in range(n)]


def test_out_of_season_species_score_zero():
    borowik = next(s for s in SPECIES if s.id == "borowik-szlachetny")
    assert model.season_factor(borowik, 2) == 0.0


def test_wet_september_beats_dry_january():
    assert model.overall_score(9, WET_AUTUMN) > model.overall_score(1, climatology(1))


def test_scores_are_between_zero_and_one():
    evidence = model.evidence_at(52.3, 20.5, _findings("kurka", 50), TODAY)
    for _, score in model.species_scores(8, WET_AUTUMN, evidence):
        assert 0.0 <= score <= 1.0


def test_base_rule_without_observations_uses_base_habitat():
    assert model.habitat_factor(None) == model.BASE_HABITAT
    assert model.habitat_factor(model.Evidence()) == model.BASE_HABITAT


def test_single_fresh_finding_weighs_strongly():
    evidence = model.evidence_at(52.3, 20.5, _findings("kurka", 1), TODAY)
    assert model.habitat_factor(evidence) > 0.75
    base = dict((s.id, p) for s, p in model.species_scores(9, WET_AUTUMN))
    observed = dict((s.id, p) for s, p in model.species_scores(9, WET_AUTUMN, evidence))
    assert observed["kurka"] > 1.7 * base["kurka"]
    assert model.overall_score(9, WET_AUTUMN, evidence) > model.overall_score(9, WET_AUTUMN)


def test_evidence_fades_with_distance_and_age():
    near = model.evidence_at(52.3, 20.5, _findings("kurka", 1, lon=20.53), TODAY).total  # ~2 km
    far = model.evidence_at(52.3, 20.5, _findings("kurka", 1, lon=20.65), TODAY).total  # ~10 km
    beyond = model.evidence_at(52.3, 20.5, _findings("kurka", 1, lon=20.8), TODAY).total  # ~20 km
    week = model.evidence_at(52.3, 20.5, _findings("kurka", 1, found_on=date(2026, 9, 8)), TODAY).total
    two_weeks = model.evidence_at(52.3, 20.5, _findings("kurka", 1, found_on=date(2026, 9, 1)), TODAY).total
    last_year = model.evidence_at(52.3, 20.5, _findings("kurka", 1, found_on=date(2025, 9, 15)), TODAY).total
    assert near > far > beyond == 0.0
    assert abs(week - 0.5) < 0.01 and abs(two_weeks - 0.25) < 0.01
    assert last_year == 0.0


def test_species_seen_nearby_ranks_higher_and_others_lower():
    observed = model.evidence_at(52.3, 20.5, _findings("podgrzybek-brunatny", 3), TODAY)
    podgrzybek = next(s for s in SPECIES if s.id == "podgrzybek-brunatny")
    kania = next(s for s in SPECIES if s.id == "kania")
    assert model.species_history_factor(podgrzybek, observed) == 1.0
    assert abs(model.species_history_factor(kania, observed) - model.UNSEEN_SPECIES) < 0.05


def test_observations_never_lower_a_species_below_the_base_rule():
    for km in (0, 5, 10, 14):
        evidence = model.evidence_at(52.3, 20.5, _findings("kurka", 1, lon=20.5 + km / 68.0), TODAY)
        base = dict((s.id, p) for s, p in model.species_scores(9, WET_AUTUMN))
        for s, p in model.species_scores(9, WET_AUTUMN, evidence):
            assert p >= base[s.id] - 1e-9, (km, s.id)


def test_mesh_covers_poland_in_5km_cells():
    mesh = poland_mesh()
    cells = sum(1 for _ in mesh.cells())
    assert 300_000 < cells * 25 < 330_000  # powierzchnia Polski: 312 700 km²
    assert inside_poland(52.23, 21.01) and inside_poland(49.30, 19.95) and inside_poland(54.35, 18.65)
    assert not inside_poland(52.52, 13.40) and not inside_poland(54.71, 20.50) and not inside_poland(49.84, 24.03)


def test_mesh_evidence_matches_point_evidence():
    mesh = poland_mesh()
    findings = _findings("kania", 2, lat=51.5, lon=19.0)
    cells = model.mesh_evidence(mesh, findings, TODAY)
    (row, col) = mesh.locate(51.5, 19.0)
    lat, lon = mesh.center(row, col)
    assert abs(cells[(row, col)].total - model.evidence_at(lat, lon, findings, TODAY).total) < 1e-9
    assert all(e.total <= cells[(row, col)].total for e in cells.values())
    assert 25 < len(cells) < 40  # koło o promieniu 15 km ≈ 28 komórek


def test_weather_field_interpolates_between_nodes():
    grid = [[WeatherSummary(10.0, 20.0, "open-meteo")] * 3, [WeatherSummary(20.0, 40.0, "open-meteo")] * 3]
    halfway = DayWeather(grid, "open-meteo").at(48.75, 14.0)
    assert halfway.mean_temp_7d == 15.0 and halfway.rain_sum_14d == 30.0


def test_weather_source_by_date():
    real = date(2026, 12, 16)
    assert weather.source_for(date(2026, 10, 2), date(2026, 10, 15), real)[1] == "open-meteo"
    assert weather.source_for(date(2026, 12, 3), date(2026, 12, 22), real)[1] == "open-meteo"
    assert weather.source_for(date(2026, 8, 3), date(2026, 8, 16), real)[1] == "open-meteo (archiwum)"
    assert weather.source_for(date(2027, 3, 1), date(2027, 3, 14), real) is None


def test_weather_store_uses_climatology_when_window_incomplete():
    import tempfile
    from pathlib import Path

    from app.store import WeatherStore

    s = WeatherStore(Path(tempfile.mkdtemp()))
    assert s.day_weather(date(2026, 9, 15)).source == "klimatologia"
    nodes = len(s.nodes)
    for i in range(14):
        s._memory[date(2026, 9, 2 + i)] = {"temps": [12.0] * nodes, "rains": [2.0] * nodes, "fetched_at": 0.0, "final": True}
    w = s.day_weather(date(2026, 9, 15))
    assert w.source == "open-meteo" and w.at(52.0, 19.0).rain_sum_14d == 28.0


def test_daily_series_rolling_windows():
    series = DailySeries(date(2026, 9, 1), [10.0] * 21, [2.0] * 21)
    summary = series.summary_on(date(2026, 9, 15))
    assert summary.mean_temp_7d == 10.0
    assert summary.rain_sum_14d == 28.0
    assert series.summary_on(date(2026, 9, 30)) is None
