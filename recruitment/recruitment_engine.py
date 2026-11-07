"""Recommends players for a club: filter candidates, score them, return a ranked shortlist.

Interface (used by the backend and Developer 4):

    recommend_players({
        "club": "Arsenal",
        "position": "Defensive Midfield",
        "budget": 20000000,          # EUR, compared against predicted value
        "max_age": 25,
        "preferred_attributes": [],  # only attributes that exist in the dataset
    })

returns

    {
        "club": "Arsenal",
        "position": "Defensive Midfield",
        "currency": "EUR",
        "recommendations": [
            {
                "player_id": 123,
                "player_name": "...",
                "age": 22,
                "club": "...",
                "predicted_value": 14000000,
                "suitability_score": 92,
                "score_breakdown": {"performance": 88, "tactical_fit": 95, ...},
                "strengths": ["..."],
                "weaknesses": ["..."],
            },
        ],
    }
"""

import pandas as pd

from recruitment import config


def recommend_players(
    requirements: dict,
    players: pd.DataFrame | None = None,
    top_n: int = config.DEFAULT_TOP_N,
) -> dict:
    """Return a ranked shortlist of players that meet `requirements`.

    `players` defaults to the loaded dataset; pass a DataFrame in tests.
    """
    # TODO: step 2 filter_candidates -> add predicted values -> step 3 score -> step 4 explain -> rank.
    raise NotImplementedError


def filter_candidates(players: pd.DataFrame, requirements: dict) -> pd.DataFrame:
    """Keep players in the requested position, within max_age, not already at the club."""
    # TODO step 2. Budget is checked after predicted values are added.
    raise NotImplementedError
