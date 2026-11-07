"""Error metrics, error breakdowns and permutation feature importance."""

import numpy as np
import pandas as pd

from research import config

VALUE_BANDS = ([-1, 1e6, 5e6, 20e6, np.inf], ["0-1m", "1-5m", "5-20m", "20m+"])
AGE_BANDS = ([-1, 21, 25, 30, np.inf], ["up to 21", "22-25", "26-30", "31+"])


def metrics(predictions: pd.DataFrame) -> dict:
    """MAE and RMSE in EUR plus row and player counts."""
    if predictions.empty:
        return {"rows": 0, "players": 0, "mae_eur": None, "rmse_eur": None}
    error = predictions["predicted"] - predictions["actual"]
    return {
        "rows": int(len(predictions)),
        "players": int(predictions["player_id"].nunique()),
        "mae_eur": float(error.abs().mean()),
        "rmse_eur": float(np.sqrt((error ** 2).mean())),
    }


def per_season(predictions: pd.DataFrame) -> dict:
    return {season: metrics(part) for season, part in predictions.groupby("season")}


def breakdowns(predictions: pd.DataFrame) -> dict:
    """Errors by position, actual value range, age band and league.

    Descriptive only: small groups are noisy, and these are never used to choose models.
    """
    groups = {
        "position": predictions["position"],
        "value_range": pd.cut(predictions["actual"], VALUE_BANDS[0], labels=VALUE_BANDS[1]),
        "age_band": pd.cut(predictions["age"], AGE_BANDS[0], labels=AGE_BANDS[1]),
        "league": predictions["league"],
    }
    result = {}
    for name, labels in groups.items():
        labels = labels.astype("string").fillna("unknown")
        result[name] = {
            str(label): {**metrics(predictions[labels == label]),
                         "mean_error_eur": float((predictions["predicted"] - predictions["actual"])[labels == label].mean())}
            for label in sorted(labels.unique())
        }
    return result


def feature_importance(model, test: pd.DataFrame, features: list[str], target: str,
                       repeats: int = 3, seed: int = config.SEED) -> list[dict]:
    """Permutation importance: how much MAE rises when one feature is shuffled.

    Computed on a walk-forward test season the model was not trained on.
    Bigger increase = the model relies on that feature more.
    """
    from valuation.data import FEATURES

    columns = FEATURES + ["position"]
    X = test[columns].reset_index(drop=True)
    actual = test[target].to_numpy(dtype=float)
    baseline = np.abs(np.maximum(0, model.predict(X)) - actual).mean()
    rng = np.random.default_rng(seed)
    result = []
    for feature in features:
        increases = []
        for _ in range(repeats):
            shuffled = X.copy()
            shuffled[feature] = rng.permutation(shuffled[feature].to_numpy())
            increases.append(np.abs(np.maximum(0, model.predict(shuffled)) - actual).mean() - baseline)
        result.append({"feature": feature, "mae_increase_eur": float(np.mean(increases))})
    return sorted(result, key=lambda item: -item["mae_increase_eur"])
