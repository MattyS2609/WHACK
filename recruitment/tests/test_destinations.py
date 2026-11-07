import pytest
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


def _clubs(*rows):
    base = {"median_signing_age": 25, "median_signing_fee_eur": 5_000_000}
    return pd.DataFrame([{**base, **row} for row in rows])


def test_destinations_accept_injected_players_and_clubs():
    players = pd.read_csv("recruitment/tests/fixtures/sample_players.csv")
    clubs = _clubs({"club_id": 1, "club_name": "Southport United", "season_start_year": 2024,
                    "estimated_budget_eur": 20_000_000})

    result = recommend_destinations(19, players=players, clubs=clubs)

    assert result["status"] == "ok"
    assert [d["club"] for d in result["destinations"]] == ["Southport United"]


def test_only_clubs_with_a_recent_season_are_ranked():
    players = pd.read_csv("recruitment/tests/fixtures/sample_players.csv")
    clubs = _clubs(
        {"club_id": 1, "club_name": "Southport United", "season_start_year": 2024, "estimated_budget_eur": 20_000_000},
        {"club_id": 2, "club_name": "Relegated Long Ago", "season_start_year": 2015, "estimated_budget_eur": 90_000_000},
    )

    result = recommend_destinations(19, players=players, clubs=clubs)

    assert "Relegated Long Ago" not in [d["club"] for d in result["destinations"]]


def test_player_without_a_recent_season_gets_insufficient_data():
    players = pd.read_csv("recruitment/tests/fixtures/sample_players.csv")
    old = players[players["player_id"] == 19].assign(player_id=999, season_start_year=2015, season="2015/16")
    clubs = _clubs({"club_id": 1, "club_name": "Southport United", "season_start_year": 2024,
                    "estimated_budget_eur": 20_000_000})

    result = recommend_destinations(999, players=pd.concat([players, old]), clubs=clubs)

    assert result["status"] == "insufficient_data"
    assert result["destinations"] == []
    assert "2015/16" in result["reason"]


def test_unknown_player_raises():
    players = pd.read_csv("recruitment/tests/fixtures/sample_players.csv")

    with pytest.raises(ValueError, match="Unknown player"):
        recommend_destinations(123456, players=players, clubs=_clubs())


def test_destination_value_matches_todays_market_value():
    players = pd.read_csv("recruitment/tests/fixtures/sample_players.csv")
    players.loc[players["player_id"] == 19, "historical_market_value_in_eur"] = 50_000_000
    clubs = _clubs({"club_id": 1, "club_name": "Southport United", "season_start_year": 2024,
                    "estimated_budget_eur": 20_000_000})

    result = recommend_destinations(19, players=players, clubs=clubs)

    assert "EUR 5,000,000 player value" in result["destinations"][0]["reasons"][0]
