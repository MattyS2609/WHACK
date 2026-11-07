"""Forecast and destinations for a player who is not in the dataset (custom analysis).

The caller supplies the value (normally Developer 2's predicted value); this module
never estimates it, so numbers stay traceable to their source.
"""

from __future__ import annotations

import math

import pandas as pd

from recruitment import config
from recruitment.data import current_players, load_players
from recruitment.destinations import WINDOWS, load_clubs, rank_clubs
from recruitment.forecasting import Forecaster

STATS = ("minutes_played", "goals", "assists")


def analyse_custom_profile(profile: dict, players: pd.DataFrame | None = None,
                           clubs: pd.DataFrame | None = None) -> dict:
    """Return `{"forecast": ..., "destinations": [window 0, 1, 2 results]}` for a custom profile.

    `profile` needs `position` (a config.POSITIONS label), `age` and `market_value`
    (EUR); `minutes_played`, `goals`, `assists` and `club` (excluded from
    destinations) are optional. Missing stats count as zero output and are
    reported in the evidence. Raises ValueError for an invalid profile.
    """
    position, age, value = _validate(profile)
    players = load_players() if players is None else players
    clubs = load_clubs() if clubs is None else clubs
    forecaster = Forecaster(players)

    missing = [name for name in STATS if _number(profile.get(name)) is None]
    minutes = max(_number(profile.get("minutes_played")) or 0.0, 1.0)
    output = (_number(profile.get("goals")) or 0.0) + (_number(profile.get("assists")) or 0.0)
    target = {"position": position, "age": age, "value": value, "performance": output / minutes * 90}
    forecast = forecaster.forecast_profile(target)
    if missing:
        forecast["evidence"].append(f"Not supplied: {', '.join(missing)}; output was treated as zero")

    squads = current_players(players)
    person = {"position": position, "age": age, "club": profile.get("club")}
    medians = {item["seasons_ahead"]: float(item["median"]) for item in forecast["forecasts"]}
    destinations, analyses = [], {}
    for window in WINDOWS:
        window_value = value if window == 0 else medians.get(window)
        if window_value is None:
            destinations.append({"window": window, "currency": config.CURRENCY, "status": "insufficient_data",
                                 "reason": f"No forecast {window} seasons ahead", "destinations": []})
            continue
        destinations.append({"window": window, "currency": config.CURRENCY, "status": "ok",
                             "destinations": rank_clubs(person, window_value, squads, clubs, analyses)})
    return {"forecast": forecast, "destinations": destinations}


def _validate(profile: dict) -> tuple[str, float, float]:
    position = profile.get("position")
    if position not in config.POSITIONS:
        raise ValueError(f"Unknown position {position!r}. Valid positions: {', '.join(config.POSITIONS)}")
    age, value = _number(profile.get("age")), _number(profile.get("market_value"))
    if age is None or not 0 < age < 100:
        raise ValueError("age must be between 0 and 100")
    if value is None or value < 0:
        raise ValueError("market_value must be a non-negative number of EUR")
    for name in STATS:
        stat = _number(profile.get(name))
        if stat is not None and stat < 0:
            raise ValueError(f"{name} cannot be negative")
    return position, age, value


def _number(value) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(number) else number
