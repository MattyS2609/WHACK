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

from data.contracts import VALUATION_FEATURES
from valuation.features import OPTIONAL_INPUTS

try:
    from valuation.serving import value_player
except ImportError:
    value_player = None


def predicted_value(player: dict) -> float:
    """Return the predicted market value (EUR) for one player record, or NaN if unknown."""
    if _predict is not None:
        try:
            # The player's serving row carries the previous valuation the selected model needs;
            # without it the baseline would return the training median for everyone.
            served = value_player(player.get(config.COLUMNS["player_id"])) if value_player else None
            if served is not None:
                return float(served["predicted_value"])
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
    # Preserve the base contract for old CSVs; forward enriched context when present.
    extras = [name for name in OPTIONAL_INPUTS if name in player and name != "feature_cutoff_date"]
    if extras and "feature_cutoff_date" in player:
        extras.append("feature_cutoff_date")
    fields = list(VALUATION_FEATURES) + extras
    return {name: _plain(player.get(name)) for name in fields}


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
