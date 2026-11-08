"""API tests for the recruitment endpoints, run against the sample players."""

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.routes import recruitment as routes
from recruitment import config

DM_REQUEST = {
    "club": "Northbridge FC",
    "position": "Defensive Midfield",
    "budget": 15_000_000,
    "max_age": 25,
}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr("recruitment.valuation._predict", None)  # use market value
    app.dependency_overrides[routes.get_players] = lambda: pd.read_csv(config.FIXTURE_CSV)
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_positions_lists_the_agreed_labels(client):
    response = client.get("/positions")

    assert response.status_code == 200
    assert response.json() == config.POSITIONS


def test_clubs_lists_club_names(client):
    assert client.get("/clubs").json() == ["Eastgate Athletic", "Northbridge FC", "Southport United"]


def test_club_needs_returns_the_analysis(client):
    response = client.get("/clubs/Northbridge FC/needs")

    assert response.status_code == 200
    assert response.json()["needs"][0] == "Defensive Midfield"


def test_unknown_club_needs_is_404_with_message(client):
    response = client.get("/clubs/Atlantis FC/needs")

    assert response.status_code == 404
    assert "Atlantis" in response.json()["detail"]


def test_recommendations_returns_ranked_shortlist(client):
    response = client.post("/recommendations", json=DM_REQUEST)

    assert response.status_code == 200
    body = response.json()
    assert {r["player_id"] for r in body["recommendations"]} == {12, 13, 19}
    assert body["currency"] == "EUR"


def test_recommendations_accepts_optional_fields(client):
    request = {**DM_REQUEST, "preferred_attributes": ["assists", "interceptions"], "weights": {"age_potential": 1}}
    body = client.post("/recommendations", json=request).json()

    assert body["ignored_attributes"] == ["interceptions"]


def test_player_forecast_endpoint_returns_forecast_shape(client):
    response = client.get("/players/19/forecast")

    body = response.json()
    assert response.status_code == 200
    assert body["player_id"] == 19
    assert {"current_value", "currency", "status", "forecasts", "comparables", "confidence", "evidence"} <= set(body)
    # The fixture has one season, so there are no comparables: horizons are explained, not guessed.
    assert body["forecasts"] == []
    assert any("No comparable players" in line for line in body["evidence"])


def test_player_destinations_endpoint_validates_window(client):
    response = client.get("/players/19/destinations?window=3")

    assert response.status_code == 422


def test_unknown_position_is_422_with_valid_options(client):
    response = client.post("/recommendations", json={**DM_REQUEST, "position": "Defensive Midfielder"})

    assert response.status_code == 422
    assert "Defensive Midfield" in str(response.json()["detail"])


def test_missing_or_invalid_fields_are_422(client):
    assert client.post("/recommendations", json={"club": "Northbridge FC"}).status_code == 422
    assert client.post("/recommendations", json={**DM_REQUEST, "budget": -5}).status_code == 422


def test_frontend_dev_server_is_allowed_by_cors(client):
    response = client.options(
        "/recommendations",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"},
    )

    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_player_destinations_endpoint_uses_injected_players(client, monkeypatch):
    clubs = pd.DataFrame([{"club_id": 1, "club_name": "Southport United", "season_start_year": 2024,
                           "estimated_budget_eur": 20_000_000, "median_signing_age": 24}])
    monkeypatch.setattr("recruitment.destinations.load_clubs", lambda: clubs)

    response = client.get("/players/19/destinations?window=1")

    assert response.status_code == 200
    assert response.json()["window"] == 1


def test_unknown_player_forecast_is_404(client):
    assert client.get("/players/123456/forecast").status_code == 404


def test_recommendations_for_a_club_outside_the_club_list_are_404(client):
    response = client.post("/recommendations", json={**DM_REQUEST, "club": "Nowhere FC"})

    assert response.status_code == 404
    assert "Nowhere FC" in response.json()["detail"]
