"""Serving-time valuations: dataset players and custom profiles.

Dataset players are valued from their latest row in `valuation_players.csv`, which
carries the previous valuation and its date at that season's feature cutoff, the
inputs the selected model needs. Without them the previous-valuation baseline falls
back to the training median, which would show every player at the same value.

Custom profiles with a previous valuation use the same selected model. Without one,
a statistics-only XGBoost (age, minutes, goals, assists) estimates the value and is
labelled as such: research hypothesis H1 shows it is far less accurate.
"""

from __future__ import annotations

from datetime import date
from functools import lru_cache
import math
from pathlib import Path
from typing import Any, Mapping

import numpy as np
import pandas as pd

from data.contracts import DATA_DIR, VALUATION_FEATURES
from .prediction import predict_player_value_with_error_band

SERVING_PATH = DATA_DIR / "processed" / "valuation_players.csv"
TRAINING_PATH = DATA_DIR / "processed" / "valuation_training_enriched.csv"
SERVING_COLUMNS = (*VALUATION_FEATURES, "previous_market_value_in_eur", "previous_valuation_date",
                   "feature_cutoff_date", "previous_season_minutes_played", "previous_season_goals",
                   "previous_season_assists", "minutes_change", "goals_change", "assists_change",
                   "historical_domestic_competition_id")
STATISTICS_MODEL = "StatisticsOnlyXGBoost"


def value_player(player_id: int | str, path: Path | str | None = None) -> dict | None:
    """Predicted value, error band and `prediction_as_of` for a dataset player, or None if unknown."""
    rows = _serving_rows(str(Path(path or SERVING_PATH)))
    row = rows.get(str(player_id))
    if row is None:
        return None
    inputs = {name: _plain(row.get(name)) for name in SERVING_COLUMNS if name in row}
    cutoff = inputs.get("feature_cutoff_date")
    return {**predict_player_value_with_error_band(inputs), "prediction_as_of": str(cutoff)[:10] if cutoff else None}


def value_custom_profile(profile: Mapping[str, Any], training_path: Path | str | None = None) -> dict:
    """Value a player who is not in the dataset.

    `profile` has `age` and optional `minutes_played`, `goals`, `assists`,
    `previous_value` (EUR) and `previous_valuation_date` (ISO date, default today).
    Raises ValueError for an invalid previous value.
    """
    stats = {"age_at_season_start": profile.get("age"),
             **{name: profile.get(name) for name in ("minutes_played", "goals", "assists")}}
    previous = profile.get("previous_value")
    if previous is not None:
        if isinstance(previous, bool) or not isinstance(previous, (int, float)) or not math.isfinite(previous) \
                or previous < 0:
            raise ValueError("previous_value must be a non-negative number of EUR")
        today = date.today().isoformat()
        valued_on = str(profile.get("previous_valuation_date") or today)
        return predict_player_value_with_error_band({
            **stats, "previous_market_value_in_eur": float(previous),
            "previous_valuation_date": valued_on, "feature_cutoff_date": max(today, valued_on)})
    return predict_from_statistics(stats, training_path)


def predict_from_statistics(stats: Mapping[str, Any], training_path: Path | str | None = None) -> dict:
    """Statistics-only estimate with its 90th-percentile validation error as a descriptive band."""
    model, radius, validation_mae = _statistics_model(str(Path(training_path or TRAINING_PATH)))
    row = pd.DataFrame([{name: _number(stats.get(name)) for name in VALUATION_FEATURES}], dtype=float)
    value = max(0.0, float(model.predict(row)[0]))
    return {
        "predicted_value": value, "currency": "EUR", "model": STATISTICS_MODEL,
        "historical_error_band": {"lower": max(0.0, value - radius), "upper": value + radius,
                                  "note": "Descriptive validation-error band; no guaranteed individual coverage"},
        "validation_mae_eur": validation_mae,
        "note": ("No previous valuation was supplied, so this estimate uses age, minutes, goals and assists only. "
                 "Research H1 found statistics alone far less accurate than a previous valuation; "
                 "add one if it is known."),
    }


@lru_cache(maxsize=2)
def _statistics_model(training_path: str):
    """XGBoost on the four base statistics, fitted on the chronological training window.

    The band radius and MAE come from the later validation window, never from training rows.
    """
    from xgboost import XGBRegressor

    from .config import TARGET_COLUMN
    from .data import chronological_split, load_data

    train, validation, _ = chronological_split(load_data(Path(training_path)))
    features = list(VALUATION_FEATURES)
    model = XGBRegressor(n_estimators=200, max_depth=4, learning_rate=0.05, objective="reg:absoluteerror",
                         tree_method="hist", random_state=42, n_jobs=1)
    model.fit(train[features].astype(float), train[TARGET_COLUMN])
    errors = np.abs(validation[TARGET_COLUMN].to_numpy() - np.maximum(0, model.predict(validation[features].astype(float))))
    return model, float(np.quantile(errors, 0.9)), float(errors.mean())


@lru_cache(maxsize=2)
def _serving_rows(path: str) -> dict[str, dict]:
    """Latest season's serving row per player, keyed by player_id as a string."""
    if not Path(path).is_file():
        return {}
    frame = pd.read_csv(path, low_memory=False)
    latest = frame.sort_values("season_start_year").drop_duplicates("player_id", keep="last")
    return {str(row["player_id"]): row for row in latest.to_dict("records")}


def _number(value) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return math.nan
    return number if math.isfinite(number) else math.nan


def _plain(value):
    """Plain Python values, with missing values as None."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    return value.item() if hasattr(value, "item") else value
