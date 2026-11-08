"""Recommends players for a club: filter candidates, score them, return a ranked shortlist.

Interface (used by the backend and Developer 4):

    recommend_players({
        "club": "Arsenal",
        "position": "Defensive Midfield",
        "budget": 20000000,          # EUR, compared against predicted value
        "max_age": 25,
        "preferred_attributes": [],  # optional; supported: config.PERFORMANCE_STATS
        "weights": {...},            # optional; overrides config.WEIGHTS, rescaled to sum to 1
    })

returns

    {
        "club": "Arsenal",
        "position": "Defensive Midfield",
        "currency": "EUR",
        "weights": {"performance": 0.35, ...},  # weights actually used
        "ignored_attributes": ["interceptions"],  # preferred attributes the data can't measure
        "recommendations": [
            {
                "player_id": 123,
                "player_name": "...",
                "age": 22,
                "position": "Defensive Midfield",
                "club": "...",
                "predicted_value": 14000000,
                "suitability_score": 92,
                "score_breakdown": {"performance": 88, "tactical_fit": 95,
                                    "value_for_money": 70, "age_potential": 83},
                "stats": {"minutes_played": 2100, "goals": 1, "assists": 4},  # + "league" once available
                "strengths": ["Strong output: 0.24 goals + assists per 90, better than 90% of players at ..."],
                "weaknesses": ["Limited minutes: 1,200 played, fewer than 70% of players at ..."],
            },
        ],
    }
"""

import pandas as pd

from recruitment import config
from recruitment.data import current_players, load_players
from recruitment.scoring import explain, resolve_weights, score_candidates, supported_attributes
from recruitment.forecasting import Forecaster
from recruitment.scope import in_scope_players, load_clubs
from recruitment.valuation import predicted_value

COL = config.COLUMNS
REQUIRED_FIELDS = ("club", "position", "budget")


def recommend_players(
    requirements: dict,
    players: pd.DataFrame | None = None,
    top_n: int = config.DEFAULT_TOP_N,
    clubs: pd.DataFrame | None = None,
) -> dict:
    """Return a ranked shortlist of players that meet `requirements`.

    `players` defaults to the loaded dataset; pass a DataFrame in tests.
    Raises ValueError if `requirements` is missing a field or names an unknown position.
    """
    _validate(requirements)
    if players is None:
        players = load_players()

    # Only players at clubs in the project's six leagues (config.LEAGUES); `clubs` defaults to the club table.
    current = in_scope_players(current_players(players), load_clubs() if clubs is None else clubs)
    position_pool = current[current[COL["position"]] == requirements["position"]]
    candidates = filter_candidates(current, requirements)
    candidates = candidates.assign(
        predicted_value=[predicted_value(p) for p in candidates.to_dict("records")]
    )
    candidates = candidates[candidates["predicted_value"] <= requirements["budget"]]
    forecaster = _forecaster(players)
    candidates = candidates.assign(
        forecast_growth_pct=[
            _forecast_growth(p, forecaster) for p in candidates.to_dict("records")
        ]
    )

    weights = resolve_weights(requirements.get("weights"))
    scored = score_candidates(candidates, requirements, weights, reference=position_pool)
    # Highest score first; on a tie, the cheaper player.
    ranked = scored.sort_values(
        ["suitability_score", "predicted_value"], ascending=[False, True]
    ).head(top_n)

    preferred = requirements.get("preferred_attributes") or []
    return {
        "club": requirements["club"],
        "position": requirements["position"],
        "currency": config.CURRENCY,
        "weights": weights,
        "ignored_attributes": [a for a in preferred if a not in supported_attributes(preferred)],
        "recommendations": [_to_recommendation(p, requirements) for p in ranked.to_dict("records")],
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


def _to_recommendation(player: dict, requirements: dict) -> dict:
    """Shape one candidate row into the agreed output format, using plain JSON-safe types."""
    strengths, weaknesses = explain(player, requirements)
    return {
        "player_id": int(player[COL["player_id"]]),
        "player_name": str(player[COL["name"]]),
        "age": int(player[COL["age"]]),
        "position": str(player[COL["position"]]),
        "club": str(player[COL["club"]]),
        "predicted_value": int(player["predicted_value"]),
        "market_value": int(player[COL["market_value"]]) if pd.notna(player.get(COL["market_value"])) else None,
        "forecast_growth_pct": round(float(player.get("forecast_growth_pct", 0.0)), 1),
        "suitability_score": int(player["suitability_score"]),
        "score_breakdown": {name: round(player[name]) for name in config.WEIGHTS},
        "stats": _stats(player),
        "strengths": strengths,
        "weaknesses": weaknesses,
    }


def _forecaster(players: pd.DataFrame) -> Forecaster | None:
    """One forecaster per request, so the player table is prepared once, not per candidate."""
    try:
        return Forecaster(players)
    except ValueError:  # table lacks forecasting columns
        return None


def _forecast_growth(player: dict, forecaster: Forecaster | None) -> float:
    """One-season forecast growth (%) as the development signal; 0 when no forecast is possible."""
    if forecaster is None:
        return 0.0
    try:
        forecast = forecaster.forecast(int(player[COL["player_id"]]), horizons=(1,))
    except (KeyError, TypeError, ValueError):
        return 0.0
    if not forecast["forecasts"]:
        return 0.0
    current = max(float(forecast["current_value"]), 1.0)
    return max(-100.0, min(100.0, (forecast["forecasts"][0]["median"] / current - 1) * 100))


def _stats(player: dict) -> dict:
    """Raw season figures behind the scores. League is included only when the dataset has it."""
    stats = {name: int(player[COL[name]]) if pd.notna(player[COL[name]]) else None
             for name in ("minutes_played", "goals", "assists")}
    if COL["league"] and pd.notna(player.get(COL["league"])):
        stats = {"league": str(player[COL["league"]]), **stats}
    return stats
