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
                "position": "Defensive Midfield",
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
from recruitment.data import load_players
from recruitment.valuation import predicted_value

COL = config.COLUMNS
REQUIRED_FIELDS = ("club", "position", "budget")


def recommend_players(
    requirements: dict,
    players: pd.DataFrame | None = None,
    top_n: int = config.DEFAULT_TOP_N,
) -> dict:
    """Return a ranked shortlist of players that meet `requirements`.

    `players` defaults to the loaded dataset; pass a DataFrame in tests.
    Raises ValueError if `requirements` is missing a field or names an unknown position.
    """
    _validate(requirements)
    if players is None:
        players = load_players()

    candidates = filter_candidates(_latest_season(players), requirements)
    candidates = candidates.assign(
        predicted_value=[predicted_value(p) for p in candidates.to_dict("records")]
    )
    candidates = candidates[candidates["predicted_value"] <= requirements["budget"]]

    # TODO step 3: score_candidates() and sort by suitability_score. Until then, order by value.
    candidates = candidates.sort_values("predicted_value", ascending=False).head(top_n)

    return {
        "club": requirements["club"],
        "position": requirements["position"],
        "currency": config.CURRENCY,
        "recommendations": [_to_recommendation(p) for p in candidates.to_dict("records")],
    }


def filter_candidates(players: pd.DataFrame, requirements: dict) -> pd.DataFrame:
    """Keep players in the requested position, within max_age, not already at the club.

    Budget is checked later, once predicted values have been added.
    """
    keep = (players[COL["position"]] == requirements["position"]) & (
        players[COL["club"]] != requirements["club"]
    )
    max_age = requirements.get("max_age")
    if max_age is not None:
        keep &= players[COL["age"]] <= max_age
    return players[keep]


def _validate(requirements: dict) -> None:
    missing = [field for field in REQUIRED_FIELDS if requirements.get(field) is None]
    if missing:
        raise ValueError(f"Missing required field(s): {', '.join(missing)}")
    if requirements["position"] not in config.POSITIONS:
        raise ValueError(
            f"Unknown position {requirements['position']!r}. "
            f"Valid positions: {', '.join(config.POSITIONS)}"
        )


def _latest_season(players: pd.DataFrame) -> pd.DataFrame:
    """Keep only each player's most recent season, so nobody is recommended twice."""
    return players.sort_values(COL["season"]).drop_duplicates(COL["player_id"], keep="last")


def _to_recommendation(player: dict) -> dict:
    """Shape one candidate row into the agreed output format, using plain JSON-safe types."""
    return {
        "player_id": int(player[COL["player_id"]]),
        "player_name": str(player[COL["name"]]),
        "age": int(player[COL["age"]]),
        "position": str(player[COL["position"]]),
        "club": str(player[COL["club"]]),
        "predicted_value": int(player["predicted_value"]),
        "suitability_score": None,  # step 3
        "score_breakdown": {},      # step 3
        "strengths": [],            # step 4
        "weaknesses": [],           # step 4
    }
