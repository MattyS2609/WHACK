"""Descriptive error slices: diagnose weaknesses without selecting on test results."""
import numpy as np
import pandas as pd


def error_breakdowns(frame, predicted):
    from .train_model import metrics
    from .config import TARGET_COLUMN, PLAYER_ID_COLUMN, TIME_COLUMN
    groups = {
        "price_band": pd.cut(frame[TARGET_COLUMN], [-1, 1e6, 5e6, 20e6, np.inf],
                             labels=["0-1m", "1-5m", "5-20m", "20m+"]),
        "age_band": pd.cut(frame.age_at_season_start, [-1, 21, 25, 30, np.inf],
                           labels=["up_to_21", "22-25", "26-30", "31+"]),
        "target_year": frame[TIME_COLUMN].dt.year,
        "horizon_days": pd.cut(frame.prediction_horizon_days, [0, 30, 90, 180, 365],
                               labels=["1-30", "31-90", "91-180", "181-365"]),
        "historical_competition": frame.historical_domestic_competition_id,
    }
    if "season" in frame:
        groups["feature_season"] = frame.season
    result = {}
    predicted = np.asarray(predicted)
    for name, labels in groups.items():
        labels = labels.astype("string").fillna("unknown")
        result[name] = {}
        for label in sorted(labels.unique()):
            mask = labels.eq(label).to_numpy(dtype=bool)
            subset = frame.loc[mask]
            result[name][str(label)] = metrics(subset[TARGET_COLUMN], predicted[mask], subset[PLAYER_ID_COLUMN])
    return result
