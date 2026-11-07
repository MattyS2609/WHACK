import pandas as pd

from data.data_pipeline import (
    _clean_transfers,
    _clubs_by_season,
    _quality_flags,
    _season_clubs,
)


def test_season_club_uses_most_appearances_and_domestic_league():
    appearances = pd.DataFrame({
        "player_id": [1, 1, 1],
        "player_club_id": [20, 10, 10],
        "date": ["2022-08-01", "2022-08-08", "2022-08-15"],
        "competition_id": ["L1", "L1", "CL"],
    })
    clubs = pd.DataFrame({
        "club_id": [10, 20],
        "name": ["Club A", "Club B"],
        "domestic_competition_id": ["L1", "ES1"],
    })

    result = _season_clubs(appearances, clubs)

    row = result.iloc[0]
    assert row["club_id_at_season"] == 10
    assert row["club_name_at_season"] == "Club A"
    assert row["league"] == "L1"


def test_club_budget_ignores_transfers_on_or_after_season_cutoff():
    player_seasons = pd.DataFrame({
        "player_id": [1],
        "season": ["2022/23"],
        "club_id_at_season": [10],
        "club_name_at_season": ["Club A"],
        "league": ["L1"],
        "historical_market_value_in_eur": [1000000],
    })
    transfers = _clean_transfers(pd.DataFrame({
        "player_id": [1, 1],
        "transfer_date": ["2021-08-01", "2022-08-01"],
        "from_club_id": [20, 30],
        "to_club_id": [10, 10],
        "transfer_fee": [9000000, 100000000],
    }))
    players = pd.DataFrame({
        "player_id": [1],
        "date_of_birth": ["2000-01-01"],
        "position": ["Midfield"],
    })

    result = _clubs_by_season(
        player_seasons, transfers, players, pd.DataFrame(), pd.DataFrame()
    )

    row = result.iloc[0]
    assert row["signings_count"] == 1
    assert row["median_signing_fee_eur"] == 9000000
    assert row["estimated_budget_eur"] == 3000000
    assert "previous three seasons" in row["budget_method"]


def test_quality_flags_count_only_information_available_at_cutoff():
    frame = pd.DataFrame({
        "player_id": [1, 1],
        "season": ["2020/21", "2021/22"],
        "feature_cutoff_date": pd.to_datetime(["2021-06-30", "2022-06-30"]),
    })
    history = pd.DataFrame({
        "player_id": [1, 1],
        "date": pd.to_datetime(["2020-08-01", "2022-08-01"]),
        "market_value_in_eur": [1000000, 2000000],
        "club_id": [10, 10],
    })

    result = _quality_flags(frame, history)

    assert result["seasons_available"].tolist() == [1, 2]
    assert result["valuations_available"].tolist() == [1, 1]
