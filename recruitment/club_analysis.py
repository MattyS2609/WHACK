"""Analyses a club's squad and identifies positional needs.

Interface (used by GET /clubs/{id}/needs):

    analyse_club("Arsenal")

returns

    {
        "club": "Arsenal",
        "positions": [
            {"position": "Defensive Midfield", "players": 1, "average_age": 31.0,
             "minutes_share": 0.42, "need_level": "high", "reasons": ["Only 1 player"]},
        ],
        "needs": ["Defensive Midfield", ...],  # most urgent first
    }
"""

import pandas as pd


def analyse_club(club: str, players: pd.DataFrame | None = None) -> dict:
    """Return the squad breakdown by position and the positions the club most needs."""
    # TODO step 5: depth per position, average age, performance, then rank needs.
    raise NotImplementedError


def list_clubs(players: pd.DataFrame | None = None) -> list[str]:
    """Return the clubs available to select (for GET /clubs)."""
    # TODO step 5.
    raise NotImplementedError
