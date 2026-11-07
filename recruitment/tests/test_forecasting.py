import pandas as pd

from recruitment.forecasting import forecast_player_value


def test_forecast_uses_only_same_position_history_and_returns_uncertainty(monkeypatch):
    players = pd.DataFrame(
        [
            {"player_id": 1, "season_start_year": 2022, "sub_position": "Centre-Forward",
             "age_at_season_start": 20, "minutes_played": 2500, "goals": 10, "assists": 4,
             "market_value_in_eur": 10_000_000, "name": "Target", "current_club_name": "A"},
            {"player_id": 1, "season_start_year": 2023, "sub_position": "Centre-Forward",
             "age_at_season_start": 21, "minutes_played": 2600, "goals": 12, "assists": 5,
             "market_value_in_eur": 14_000_000, "name": "Target", "current_club_name": "A"},
            {"player_id": 2, "season_start_year": 2022, "sub_position": "Centre-Forward",
             "age_at_season_start": 21, "minutes_played": 2400, "goals": 9, "assists": 4,
             "market_value_in_eur": 9_000_000, "name": "Comp", "current_club_name": "B"},
            {"player_id": 2, "season_start_year": 2023, "sub_position": "Centre-Forward",
             "age_at_season_start": 22, "minutes_played": 2500, "goals": 11, "assists": 5,
             "market_value_in_eur": 13_000_000, "name": "Comp", "current_club_name": "B"},
            {"player_id": 3, "season_start_year": 2022, "sub_position": "Goalkeeper",
             "age_at_season_start": 20, "minutes_played": 2500, "goals": 0, "assists": 0,
             "market_value_in_eur": 100_000_000, "name": "Wrong Position", "current_club_name": "C"},
            {"player_id": 3, "season_start_year": 2023, "sub_position": "Goalkeeper",
             "age_at_season_start": 21, "minutes_played": 2500, "goals": 0, "assists": 0,
             "market_value_in_eur": 200_000_000, "name": "Wrong Position", "current_club_name": "C"},
        ]
    )
    monkeypatch.setattr("recruitment.forecasting.load_players", lambda: players)

    result = forecast_player_value(1, horizons=(1,))

    assert result["current_value"] == 14_000_000
    assert result["forecasts"][0]["median"] == 18_000_000
    assert result["forecasts"][0]["low"] <= result["forecasts"][0]["median"] <= result["forecasts"][0]["high"]
    assert result["comparables"] == 1
    assert result["confidence"] == "low"
    assert "Centre-Forwards" in result["evidence"][0]
