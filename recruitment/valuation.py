"""Gets a player's predicted market value from Developer 2's model.

Until valuation/prediction.py exposes predict_player_value(), this falls back
to the player's current Transfermarkt market value so the engine still works.
"""

from recruitment import config

try:
    from valuation.prediction import predict_player_value as _predict
except ImportError:
    _predict = None


def predicted_value(player: dict) -> float:
    """Return the predicted market value (EUR) for one player record."""
    if _predict is not None:
        return float(_predict(player)["predicted_value"])
    return float(player[config.COLUMNS["market_value"]])
