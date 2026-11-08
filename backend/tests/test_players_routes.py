"""Player profile and custom-analysis endpoints, against the sample players."""

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.routes import players as routes
from recruitment import config


@pytest.fixture
def client(monkeypatch):
    sample = pd.read_csv(config.FIXTURE_CSV)
    monkeypatch.setattr(routes, "_players", lambda: sample)
    monkeypatch.setattr(routes, "_all_players", lambda: sample)
    monkeypatch.setattr(routes, "value_player", lambda player_id: {
        "predicted_value": 1_000_000.0 * int(player_id), "currency": "EUR", "model": "PreviousValueBaseline",
        "historical_error_band": {"lower": 0.0, "upper": 1.0, "note": "test"}, "prediction_as_of": "2025-05-31"})
    return TestClient(app)


def test_profiles_use_each_players_own_valuation(client):
    first, second = client.get("/players/19").json(), client.get("/players/1").json()

    assert first["predicted_value"] == 19_000_000
    assert second["predicted_value"] == 1_000_000
    assert first["prediction_as_of"] == "2025-05-31"


def test_custom_analysis_returns_value_forecast_and_destinations(client, monkeypatch):
    monkeypatch.setattr(routes, "value_custom_profile", lambda profile: {
        "predicted_value": 8_000_000.0, "currency": "EUR", "model": "StatisticsOnlyXGBoost",
        "historical_error_band": {"lower": 1.0, "upper": 2.0, "note": "test"}})
    seen = {}

    def fake_analysis(profile, players=None):
        seen.update(profile)
        return {"forecast": {"forecasts": [{"seasons_ahead": 1, "median": 9_000_000, "low": 1, "high": 2}],
                             "confidence": "high", "evidence": ["e"], "status": "ok"},
                "destinations": [{"window": w, "status": "ok", "destinations": []} for w in (0, 1, 2)]}

    monkeypatch.setattr(routes, "analyse_custom_profile", fake_analysis)

    body = client.post("/custom-player/analyse", json={"name": "X", "age": 21, "position": "Central Midfield",
                                                       "goals": 5}).json()

    assert body["predicted_value"] == 8_000_000
    assert body["model"] == "StatisticsOnlyXGBoost"
    assert seen["market_value"] == 8_000_000  # forecasts start from the predicted value
    assert body["forecasts"][0]["median"] == 9_000_000
    assert [item["window"] for item in body["destination_windows"]] == [0, 1, 2]


def test_custom_analysis_rejects_unknown_positions(client):
    response = client.post("/custom-player/analyse", json={"name": "X", "age": 21, "position": "Sweeper"})

    assert response.status_code == 422


def test_research_allowed_is_registered_once():
    from backend.routes import research

    paths = [route.path for route in research.router.routes if route.path == "/research/allowed"]

    assert len(paths) == 1
    assert "hyperparameters" in TestClient(app).get("/research/allowed").json()


def test_profile_includes_season_by_season_trajectory(client):
    body = client.get("/players/19").json()

    assert body["season_stats"], "expected at least one season"
    assert {"season", "minutes_played", "goals", "assists", "season_value"} <= set(body["season_stats"][0])


def test_search_ignores_accents_and_case(client, monkeypatch):
    sample = pd.read_csv(config.FIXTURE_CSV)
    sample.loc[sample["player_id"] == 19, "name"] = "Orkun Kökçü"
    monkeypatch.setattr(routes, "_players", lambda: sample)

    names = [p["name"] for p in client.get("/players?search=kokcu").json()]

    assert names == ["Orkun Kökçü"]


def _row(pid, name, club, value, league="GB1"):
    return {"player_id": pid, "name": name, "sub_position": "Centre-Forward", "age_at_season_start": 25,
            "current_club_name": club, "league": league, "market_value_in_eur": value, "minutes_played": 2000,
            "goals": 5, "assists": 2, "season_start_year": 2024, "season": "2024/25"}


SEARCH_PLAYERS = pd.DataFrame([
    _row(1, "Ibrahim Salah", "Home FC", 10_000_000), _row(2, "Mohamed Salah", "Home FC", 50_000_000),
    _row(3, "Anass Salah-Eddine", "Home FC", 5_000_000), _row(4, "Tom Mosalah", "Home FC", 90_000_000),
    _row(5, "Ethan Mbappé", "Away FC", 1_000_000, league="FR1"), _row(6, "Kylian Mbappé", "Away FC", 180_000_000),
    _row(7, "Far Away Salah", "Far FC", 99_000_000, league="TR1"),
])
SEARCH_CLUBS = pd.DataFrame([
    {"club_id": 1, "club_name": "Home FC", "league": "GB1", "season_start_year": 2024},
    {"club_id": 2, "club_name": "Away FC", "league": "ES1", "season_start_year": 2024},
    {"club_id": 3, "club_name": "Far FC", "league": "TR1", "season_start_year": 2024},
])


@pytest.fixture
def search_client(client, monkeypatch):
    monkeypatch.setattr(routes, "_players", lambda: SEARCH_PLAYERS)
    monkeypatch.setattr(routes, "_clubs", lambda: SEARCH_CLUBS)
    return client


def _names(client, query):
    return [p["name"] for p in client.get("/players", params={"search": query}).json()]


def test_without_a_search_the_list_is_the_most_valuable_players_in_the_six_leagues(search_client):
    assert _names(search_client, "") == ["Kylian Mbappé", "Tom Mosalah", "Mohamed Salah", "Ibrahim Salah",
                                         "Anass Salah-Eddine", "Ethan Mbappé"]


def test_results_rank_name_words_before_partial_matches_then_by_value(search_client):
    assert _names(search_client, "salah") == ["Mohamed Salah", "Ibrahim Salah", "Anass Salah-Eddine", "Tom Mosalah"]
    assert _names(search_client, "mbappe") == ["Kylian Mbappé", "Ethan Mbappé"]


def test_a_full_name_match_comes_first(search_client):
    assert _names(search_client, "ibrahim salah")[0] == "Ibrahim Salah"


def test_players_at_clubs_outside_the_six_leagues_are_not_listed(search_client):
    assert "Far Away Salah" not in _names(search_client, "far away")


def test_profile_league_is_the_current_clubs_league(search_client):
    body = search_client.get("/players/5").json()

    assert body["club"] == "Away FC" and body["league"] == "ES1"


def test_valuation_history_loads_whatever_the_working_directory(client, monkeypatch, tmp_path):
    history = tmp_path / "valuation_history.csv"
    pd.DataFrame({"player_id": [19, 19, 7], "date": ["2024-06-01", "2023-06-01", "2024-01-01"],
                  "market_value_in_eur": [5_000_000, 3_000_000, 1], "club_id": [1, 1, 2]}).to_csv(history, index=False)
    monkeypatch.setattr(routes, "VALUATION_HISTORY_PATH", history)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    body = client.get("/players/19").json()

    assert body["valuation_history"] == [{"date": "2023-06-01", "value": 3_000_000.0},
                                         {"date": "2024-06-01", "value": 5_000_000.0}]
