"""Gets a player's predicted market value from Developer 2's model.

Falls back to the player's current Transfermarkt market value (with a warning)
while valuation/prediction.py is missing or no model has been trained yet, so
the engine still works. Other valuation errors (e.g. invalid input) are raised.
"""

import warnings

from recruitment import config

try:
    from valuation.prediction import predict_player_value as _predict
except ImportError:
    _predict = None


def predicted_value(player: dict) -> float:
    """Return the predicted market value (EUR) for one player record."""
    if _predict is not None:
        try:
            return float(_predict(player)["predicted_value"])
        except FileNotFoundError:
            warnings.warn(
                "No trained valuation model yet; using current market value instead.",
                stacklevel=2,
            )
    return float(player[config.COLUMNS["market_value"]])
