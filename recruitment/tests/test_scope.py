import pandas as pd

from recruitment import config
from recruitment.club_analysis import list_clubs
from recruitment.destinations import recommend_destinations
from recruitment.recruitment_engine import recommend_players
from recruitment.scope import in_scope_clubs, in_scope_players


def _clubs(*rows):
    return pd.DataFrame([{"club_id": cid, "club_name": name, "league": league, "season_start_year": season,
                          "estimated_budget_eur": 50_000_000, "median_signing_age": 25}
                         for cid, name, league, season in rows])


SCOPED = _clubs((1, "Northbridge FC", "GB1", 2024), (2, "Southport United", "GB1", 2024),
                (3, "Eastgate Athletic", "TR1", 2024))


def test_the_six_leagues_come_from_one_definition():
    assert set(config.LEAGUES) == {"GB1", "ES1", "IT1", "L1", "FR1", "NL1"}


def test_a_clubs_league_is_its_latest_seasons_league():
    clubs = _clubs((1, "Promoted FC", "GB1", 2023), (1, "Promoted FC", "TR1", 2024))

    assert in_scope_clubs(clubs).empty


def test_players_are_matched_by_club_id_when_available():
    players = pd.DataFrame({"current_club_id": [1, 3], "current_club_name": ["Renamed", "Eastgate Athletic"]})

    assert in_scope_players(players, SCOPED)["current_club_id"].tolist() == [1]


def test_players_are_matched_by_name_without_ids(players):
    kept = in_scope_players(players, SCOPED)

    assert "Eastgate Athletic" not in set(kept[config.COLUMNS["club"]])
    assert len(kept) < len(players)


def test_without_league_information_nothing_is_filtered(players):
    assert len(in_scope_players(players, SCOPED.drop(columns="league"))) == len(players)


def test_club_selector_lists_only_in_scope_clubs(players):
    assert list_clubs(players, clubs=SCOPED) == ["Northbridge FC", "Southport United"]


def test_shortlists_exclude_players_at_out_of_scope_clubs(players):
    result = recommend_players({"club": "Northbridge FC", "position": "Defensive Midfield", "budget": 1e9},
                               players, clubs=SCOPED)

    assert result["recommendations"]
    assert all(item["club"] != "Eastgate Athletic" for item in result["recommendations"])


def test_destinations_rank_only_in_scope_clubs(players):
    result = recommend_destinations(1, players=players, clubs=SCOPED)

    assert "Eastgate Athletic" not in [item["club"] for item in result["destinations"]]


def test_a_club_table_describing_none_of_the_players_clubs_filters_nothing(players):
    unrelated = _clubs((90, "Somewhere Else FC", "TR1", 2024))

    assert len(in_scope_players(players, unrelated)) == len(players)
