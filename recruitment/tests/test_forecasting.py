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


def _row(player_id, season, value, position="Centre-Forward", age=None, **extra):
    return {"player_id": player_id, "season_start_year": season, "sub_position": position,
            "age_at_season_start": age if age is not None else 20 + season - 2020,
            "minutes_played": 2500, "goals": 5, "assists": 2, "market_value_in_eur": value,
            "name": f"P{player_id}", "current_club_name": "A", **extra}


def test_comparables_never_use_values_observed_after_the_forecast_season():
    players = pd.DataFrame([
        _row(1, 2021, 10_000_000), _row(1, 2022, 10_000_000),
        # Known by 2022: 2021 -> 2022 rose by 2m.
        _row(2, 2021, 10_000_000), _row(2, 2022, 12_000_000),
        # Only observable in 2023, after the target's latest season: must be ignored.
        _row(2, 2023, 40_000_000),
    ])

    result = forecast_player_value(1, horizons=(1,), players=players)

    assert result["forecasts"][0]["median"] == 12_000_000
    assert result["comparables"] == 1


def test_season_values_come_from_the_historical_valuation_when_available():
    players = pd.DataFrame([
        _row(1, 2022, 50_000_000, historical_market_value_in_eur=8_000_000),
        _row(1, 2023, 50_000_000, historical_market_value_in_eur=10_000_000),
        _row(2, 2022, 50_000_000, historical_market_value_in_eur=9_000_000),
        _row(2, 2023, 50_000_000, historical_market_value_in_eur=12_000_000),
    ])

    from recruitment.forecasting import Forecaster

    # Comparables use season values (+3m), never today's 50m.
    result = Forecaster(players, from_todays_value=False).forecast(1, horizons=(1,))

    assert result["current_value"] == 10_000_000
    assert result["forecasts"][0]["median"] == 13_000_000


def test_players_without_a_recent_season_get_insufficient_data_not_an_error():
    players = pd.DataFrame([
        _row(1, 2018, 5_000_000), _row(1, 2019, 6_000_000),
        _row(2, 2023, 9_000_000), _row(2, 2024, 9_000_000),
    ])

    result = forecast_player_value(1, players=players)

    assert result["status"] == "insufficient_data"
    assert result["forecasts"] == []
    assert "2019" in result["evidence"][0]


def test_horizons_without_comparables_are_omitted_rather_than_guessed():
    players = pd.DataFrame([
        _row(1, 2022, 10_000_000), _row(1, 2023, 10_000_000),
        _row(2, 2022, 10_000_000), _row(2, 2023, 11_000_000),
    ])

    result = forecast_player_value(1, horizons=(1, 2), players=players)

    assert [f["seasons_ahead"] for f in result["forecasts"]] == [1]
    assert any("2 seasons ahead" in line for line in result["evidence"])


def test_forecaster_prepares_the_player_table_once_for_many_forecasts(monkeypatch):
    from recruitment import forecasting

    players = pd.DataFrame([_row(pid, season, 10_000_000 + pid) for pid in range(1, 6) for season in (2022, 2023)])
    calls = []
    original = forecasting.season_table
    monkeypatch.setattr(forecasting, "season_table", lambda frame: calls.append(1) or original(frame))

    forecaster = forecasting.Forecaster(players)
    for pid in range(1, 6):
        forecaster.forecast(pid, horizons=(1,))

    assert len(calls) == 1


def test_forecast_starts_from_todays_market_value_like_the_profile():
    # Latest season ended at 30m, but today's value (what /players/{id} shows) is 25m.
    players = pd.DataFrame([
        _row(1, 2023, 25_000_000, historical_market_value_in_eur=27_000_000),
        _row(1, 2024, 25_000_000, historical_market_value_in_eur=30_000_000),
        _row(2, 2023, 25_000_000, historical_market_value_in_eur=28_000_000),
        _row(2, 2024, 25_000_000, historical_market_value_in_eur=31_000_000),
    ])

    result = forecast_player_value(1, horizons=(1,), players=players)

    assert result["current_value"] == 25_000_000
    assert result["forecasts"][0]["median"] == 28_000_000  # 25m plus the comparable's +3m


def test_forecaster_can_start_from_season_values_for_backtests():
    from recruitment.forecasting import Forecaster

    players = pd.DataFrame([
        _row(1, 2023, 99_000_000, historical_market_value_in_eur=27_000_000),
        _row(1, 2024, 99_000_000, historical_market_value_in_eur=30_000_000),
    ])

    assert Forecaster(players, from_todays_value=False).forecast(1, horizons=(1,))["current_value"] == 30_000_000
