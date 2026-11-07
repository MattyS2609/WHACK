import pandas as pd
import pytest

from recruitment import analyse_custom_profile


def _row(player_id, season, value, position="Centre-Forward", club="A"):
    return {"player_id": player_id, "season": f"{season}/{str(season + 1)[-2:]}", "season_start_year": season,
            "sub_position": position, "position": "Attack", "age_at_season_start": 20 + season - 2022,
            "minutes_played": 2500, "goals": 8, "assists": 3, "market_value_in_eur": value,
            "name": f"P{player_id}", "current_club_name": club}


PLAYERS = pd.DataFrame([
    _row(1, 2022, 10_000_000, club="Northbridge FC"), _row(1, 2023, 13_000_000, club="Northbridge FC"),
    _row(2, 2022, 9_000_000, club="Southport United"), _row(2, 2023, 11_000_000, club="Southport United"),
    _row(3, 2022, 1_000_000, position="Goalkeeper"), _row(3, 2023, 50_000_000, position="Goalkeeper"),
])
CLUBS = pd.DataFrame([
    {"club_id": 1, "club_name": "Northbridge FC", "season_start_year": 2023, "estimated_budget_eur": 30_000_000,
     "median_signing_age": 22},
    {"club_id": 2, "club_name": "Southport United", "season_start_year": 2023, "estimated_budget_eur": 5_000_000,
     "median_signing_age": 27},
])
PROFILE = {"position": "Centre-Forward", "age": 21, "market_value": 10_000_000,
           "minutes_played": 2400, "goals": 8, "assists": 3, "club": "Southport United"}


def test_custom_profile_forecasts_from_same_position_comparables():
    result = analyse_custom_profile(PROFILE, players=PLAYERS, clubs=CLUBS)

    forecast = result["forecast"]
    assert forecast["player_id"] == "custom"
    assert forecast["current_value"] == 10_000_000
    # Two same-position comparables each gained 2-3m; the goalkeeper's +49m is ignored.
    assert 12_000_000 <= forecast["forecasts"][0]["median"] <= 13_000_000


def test_custom_profile_ranks_destinations_for_each_window_excluding_own_club():
    result = analyse_custom_profile(PROFILE, players=PLAYERS, clubs=CLUBS)

    assert [d["window"] for d in result["destinations"]] == [0, 1, 2]
    now = result["destinations"][0]
    assert now["status"] == "ok"
    assert [club["club"] for club in now["destinations"]] == ["Northbridge FC"]
    # No one in the data was observed two seasons ahead, so window 2 is explained, not guessed.
    assert result["destinations"][2]["status"] == "insufficient_data"


def test_missing_stats_are_reported_not_invented():
    profile = {key: value for key, value in PROFILE.items() if key not in {"goals", "assists"}}

    result = analyse_custom_profile(profile, players=PLAYERS, clubs=CLUBS)

    assert any("goals" in line for line in result["forecast"]["evidence"])


@pytest.mark.parametrize("bad", [{"position": "Sweeper"}, {"age": 0}, {"market_value": -1}, {"market_value": None}])
def test_invalid_profiles_are_rejected(bad):
    with pytest.raises(ValueError):
        analyse_custom_profile({**PROFILE, **bad}, players=PLAYERS, clubs=CLUBS)
