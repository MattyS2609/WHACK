"""Gets a player's predicted market value from Developer 2's model.

Translates a dataset row into exactly the inputs Developer 2's model expects
(see valuation/README.md), whatever Developer 1 names the columns.

Falls back to the player's current Transfermarkt market value (with a warning)
while valuation/prediction.py is missing or no model has been trained yet, so
the engine still works. Other valuation errors (e.g. invalid input) are raised.
"""

import math
import warnings

from recruitment import config

try:
    from valuation.prediction import predict_player_value as _predict
except ImportError:
    _predict = None

# Developer 2's model input key -> logical column name in config.COLUMNS.
MODEL_INPUTS = {
    "age": "age",
    "minutes_played": "minutes_played",
    "goals": "goals",
    "assists": "assists",
    "position": "broad_position",
    "league": "league",
    "club": "club",
}


def predicted_value(player: dict) -> float:
    """Return the predicted market value (EUR) for one player record, or NaN if unknown."""
    if _predict is not None:
        try:
            return float(_predict(model_input(player))["predicted_value"])
        except FileNotFoundError:
            warnings.warn(
                "No trained valuation model yet; using current market value instead.",
                stacklevel=2,
            )
    value = player.get(config.COLUMNS["market_value"])
    return float(value) if value is not None else math.nan


def model_input(player: dict) -> dict:
    """Build Developer 2's model input from a dataset row. Missing values become None."""
    return {key: _plain(player.get(config.COLUMNS[name])) if config.COLUMNS[name] else None
            for key, name in MODEL_INPUTS.items()}


def _plain(value):
    """Convert pandas/numpy values to plain Python, with missing values as None."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if hasattr(value, "item"):
        value = value.item()
        if isinstance(value, float) and math.isnan(value):
            return None
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value
