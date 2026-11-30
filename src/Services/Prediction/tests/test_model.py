from app import model
from app.species import SPECIES
from app.weather import WeatherSummary, climatology

WET_AUTUMN = WeatherSummary(mean_temp_7d=13.0, rain_sum_14d=45.0, source="test")


def test_out_of_season_species_score_zero():
    borowik = next(s for s in SPECIES if s.id == "borowik-szlachetny")
    assert model.season_factor(borowik, 2) == 0.0


def test_wet_september_beats_dry_january():
    wet = model.overall_score(52.3, 20.5, 9, WET_AUTUMN)
    dry = model.overall_score(52.3, 20.5, 1, climatology(1))
    assert wet > dry


def test_scores_are_between_zero_and_one():
    for _, score in model.species_scores(50.0, 20.0, 8, WET_AUTUMN):
        assert 0.0 <= score <= 1.0


def _findings(species_id: str, n: int) -> list:
    from app.history import PastFinding

    return [PastFinding(species_id, 52.3, 20.5) for _ in range(n)]


def test_findings_nearby_raise_overall_score():
    empty = model.LocalHistory.of([])
    busy = model.LocalHistory.of(_findings("kurka", 12))
    assert model.overall_score(52.3, 20.5, 9, WET_AUTUMN, busy) > model.overall_score(52.3, 20.5, 9, WET_AUTUMN, empty)


def test_species_seen_nearby_ranks_higher():
    local = model.LocalHistory.of(_findings("podgrzybek-brunatny", 8))
    scores = dict((s.id, p) for s, p in model.species_scores(52.3, 20.5, 9, WET_AUTUMN, local))
    base = dict((s.id, p) for s, p in model.species_scores(52.3, 20.5, 9, WET_AUTUMN, model.LocalHistory.of([])))
    assert scores["podgrzybek-brunatny"] > base["podgrzybek-brunatny"]


def test_grid_histories_spreads_to_neighbours():
    from app.history import PastFinding

    grid = model.grid_histories([PastFinding("kania", 0.5, 0.5)], 0.0, 0.0, 1.0, 1.0, 3)
    assert grid[0][0].total == 1
    assert grid[1][1].by_species["kania"] == 0.5
    assert grid[2][2].total == 0


def test_daily_series_rolling_windows():
    from datetime import date

    from app.weather import DailySeries

    series = DailySeries(date(2026, 9, 1), [10.0] * 21, [2.0] * 21)
    summary = series.summary_for(14)
    assert summary.mean_temp_7d == 10.0
    assert summary.rain_sum_14d == 28.0
