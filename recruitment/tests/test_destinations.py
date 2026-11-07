import pandas as pd

from recruitment.destinations import recommend_destinations


def test_destinations_explain_estimated_budget_and_need(monkeypatch):
    players = pd.read_csv("recruitment/tests/fixtures/sample_players.csv")
    clubs = pd.DataFrame([
        {"club_id": "a", "club_name": "Northbridge FC", "season_start_year": 2024,
         "estimated_budget_eur": 1_000_000, "median_signing_age": 30, "median_signing_fee_eur": 5_000_000},
        {"club_id": "b", "club_name": "Southport United", "season_start_year": 2024,
         "estimated_budget_eur": 20_000_000, "median_signing_age": 22, "median_signing_fee_eur": 10_000_000},
    ])
    monkeypatch.setattr("recruitment.destinations.load_players", lambda: players)
    monkeypatch.setattr("recruitment.destinations.load_clubs", lambda: clubs)

    result = recommend_destinations(19)

    assert result["player_id"] == 19
    assert result["destinations"][0]["club"] == "Southport United"
    assert "estimated budget" in " ".join(result["destinations"][0]["reasons"]).lower()
    assert "need" in " ".join(result["destinations"][0]["reasons"]).lower()
