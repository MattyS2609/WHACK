import pandas as pd

from recruitment.backtest import backtest_forecasts, backtest_recommendations


def test_recommendation_backtest_returns_hypothesis_result():
    players = pd.DataFrame([
        {"player_id": 1, "season_start_year": 2022, "sub_position": "Centre-Forward",
         "age_at_season_start": 21, "minutes_played": 2500, "goals": 10, "assists": 2,
         "market_value_in_eur": 10_000_000, "current_club_name": "A", "name": "One"},
        {"player_id": 1, "season_start_year": 2023, "sub_position": "Centre-Forward",
         "age_at_season_start": 22, "minutes_played": 2500, "goals": 12, "assists": 3,
         "market_value_in_eur": 15_000_000, "current_club_name": "A", "name": "One"},
        {"player_id": 2, "season_start_year": 2022, "sub_position": "Centre-Forward",
         "age_at_season_start": 22, "minutes_played": 2200, "goals": 5, "assists": 1,
         "market_value_in_eur": 10_000_000, "current_club_name": "B", "name": "Two"},
        {"player_id": 2, "season_start_year": 2023, "sub_position": "Centre-Forward",
         "age_at_season_start": 23, "minutes_played": 2200, "goals": 6, "assists": 1,
         "market_value_in_eur": 11_000_000, "current_club_name": "B", "name": "Two"},
    ])
    result = backtest_recommendations(players, as_of_season=2022, draws=20)

    assert result["id"] == "H3-recommendations"
    assert "ci_95" in result and len(result["ci_95"]) == 2
    assert result["verdict"] in {"real", "lucky", "inconclusive"}


def test_forecast_backtest_compares_with_unchanged_baseline():
    players = pd.DataFrame([
        {"player_id": 1, "season_start_year": 2021, "sub_position": "Centre-Forward",
         "age_at_season_start": 20, "minutes_played": 2500, "goals": 10, "assists": 2,
         "market_value_in_eur": 8_000_000, "name": "One", "current_club_name": "A"},
        {"player_id": 1, "season_start_year": 2022, "sub_position": "Centre-Forward",
         "age_at_season_start": 21, "minutes_played": 2500, "goals": 11, "assists": 2,
         "market_value_in_eur": 12_000_000, "name": "One", "current_club_name": "A"},
        {"player_id": 1, "season_start_year": 2023, "sub_position": "Centre-Forward",
         "age_at_season_start": 22, "minutes_played": 2500, "goals": 12, "assists": 3,
         "market_value_in_eur": 16_000_000, "name": "One", "current_club_name": "A"},
    ])

    result = backtest_forecasts(players, as_of_season=2022, draws=20)

    assert result["id"] == "H3-forecast"
    assert result["baseline"]["model"] == "value_unchanged"
    assert len(result["ci_95"]) == 2
