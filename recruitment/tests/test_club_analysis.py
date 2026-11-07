"""Behaviour tests for analyse_club() and list_clubs()."""

import pandas as pd
import pytest

from recruitment import config
from recruitment.club_analysis import analyse_club, list_clubs


def position(result, name):
    return next(p for p in result["positions"] if p["position"] == name)


def test_thin_ageing_position_is_flagged_as_a_high_need(players):
    # Northbridge FC has one 33-year-old defensive midfielder with low output.
    result = analyse_club("Northbridge FC", players=players)
    dm = position(result, "Defensive Midfield")

    assert "Defensive Midfield" in result["needs"]
    assert dm["need_level"] == "high"
    assert dm["players"] == 1 and dm["names"] == ["Eli Stub"]
    assert any("33" in reason for reason in dm["reasons"])
    assert any("1 player" in reason for reason in dm["reasons"])


def test_empty_position_is_a_high_need(players):
    # Northbridge FC has no left-back.
    lb = position(analyse_club("Northbridge FC", players=players), "Left-Back")

    assert lb["players"] == 0
    assert lb["average_age"] is None
    assert lb["need_level"] == "high"
    assert lb["reasons"] == ["No players"]


def test_young_productive_well_stocked_position_is_not_a_need(players):
    # Southport United has two young, productive defensive midfielders.
    result = analyse_club("Southport United", players=players)
    dm = position(result, "Defensive Midfield")

    assert dm["need_level"] == "none" and dm["reasons"] == []
    assert "Defensive Midfield" not in result["needs"]


def test_goalkeeper_output_is_not_judged(players):
    gk = position(analyse_club("Northbridge FC", players=players), "Goalkeeper")

    assert not any("output" in reason.lower() for reason in gk["reasons"])


def test_needs_list_high_before_medium(players):
    result = analyse_club("Northbridge FC", players=players)
    levels = [position(result, name)["need_level"] for name in result["needs"]]

    assert levels == sorted(levels, key=lambda level: level != "high")
    assert set(levels) <= {"high", "medium"}


def test_every_configured_position_is_reported(players):
    result = analyse_club("Eastgate Athletic", players=players)

    assert [p["position"] for p in result["positions"]] == config.POSITIONS
    assert result["club"] == "Eastgate Athletic"


def test_unknown_club_is_rejected(players):
    with pytest.raises(ValueError, match="Atlantis"):
        analyse_club("Atlantis FC", players=players)


def test_list_clubs_returns_each_club_once_sorted(players):
    assert list_clubs(players=players) == ["Eastgate Athletic", "Northbridge FC", "Southport United"]


def test_retired_players_are_not_counted_in_the_club_list(players):
    col = config.COLUMNS
    retired = players[players[col["player_id"]] == 12].assign(
        **{col["player_id"]: 99, col["season"]: 2018, col["club"]: "Defunct Rovers"}
    )
    data = pd.concat([players, retired], ignore_index=True)

    assert "Defunct Rovers" not in list_clubs(players=data)
