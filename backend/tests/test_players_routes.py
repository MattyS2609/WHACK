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
