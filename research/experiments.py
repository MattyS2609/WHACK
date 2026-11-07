"""Experiments: a validated config, trained and tested walk-forward, reproducibly.

An experiment config:
    {"model": "xgboost", "features": [...], "hyperparameters": {...},
     "position_specific": false, "train_seasons": "all", "test_seasons": [...]}

For each test season S, the model is trained only on earlier seasons whose target
valuation was observed on or before S's feature cutoff, so nothing it learns comes
from after the prediction date. The final season is evaluated the same way but kept
separate: it is reported, never used to choose or judge anything.
"""

import hashlib
import json
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from research import config
from valuation.data import FEATURES
from valuation.models import PreviousValueRegressor

TARGET = "next_market_value_in_eur"


# ---------------------------------------------------------------- config validation

def normalize_config(raw: dict) -> dict:
    """Validate an experiment config and fill defaults. Raises ValueError with a reason."""
    if not isinstance(raw, dict):
        raise ValueError("Experiment config must be an object")
    known = {"model", "features", "hyperparameters", "position_specific", "train_seasons", "test_seasons"}
    unknown = set(raw) - known
    if unknown:
        raise ValueError(f"Unknown config field(s): {', '.join(sorted(unknown))}")

    model = raw.get("model")
    if model not in config.MODELS:
        raise ValueError(f"Unknown model {model!r}. Allowed: {', '.join(config.MODELS)}")

    features = _features(model, raw.get("features"))
    hyperparameters = _hyperparameters(model, raw.get("hyperparameters") or {})

    position_specific = raw.get("position_specific", False)
    if not isinstance(position_specific, bool):
        raise ValueError("position_specific must be true or false")
    if position_specific and model not in config.LEARNING_MODELS:
        raise ValueError(f"position_specific needs a learning model ({', '.join(sorted(config.LEARNING_MODELS))})")

    return {
        "model": model,
        "features": features,
        "hyperparameters": hyperparameters,
        "position_specific": position_specific,
        "train_seasons": _train_seasons(raw.get("train_seasons", "all")),
        "test_seasons": _test_seasons(raw.get("test_seasons", config.WALK_FORWARD_SEASONS)),
    }


def experiment_id(normalized: dict) -> str:
    """Deterministic ID: the same config always maps to the same experiment."""
    digest = hashlib.sha1(json.dumps(normalized, sort_keys=True).encode()).hexdigest()
    return f"exp-{digest[:10]}"


def _features(model: str, features) -> list[str]:
    if model == "median":
        return []
    if model == "previous_value":
        return ["previous_market_value_in_eur"]
    if not isinstance(features, list) or not features:
        raise ValueError("features must be a non-empty list for learning models")
    resolved = [config.FEATURE_ALIASES.get(f, f) for f in features]
    bad = [f for f in resolved if f not in config.ALLOWED_FEATURES]
    if bad:
        raise ValueError(f"Unknown feature(s): {', '.join(bad)}. Allowed: {', '.join(config.ALLOWED_FEATURES)}")
    return sorted(set(resolved), key=config.ALLOWED_FEATURES.index)


def _hyperparameters(model: str, given: dict) -> dict:
    if not isinstance(given, dict):
        raise ValueError("hyperparameters must be an object")
    allowed = config.MODELS[model]
    unknown = set(given) - set(allowed)
    if unknown:
        raise ValueError(f"Unknown hyperparameter(s) for {model}: {', '.join(sorted(unknown))}")
    merged = {**config.DEFAULT_HYPERPARAMETERS.get(model, {}), **given}
    for name, value in merged.items():
        kind, low, high = allowed[name]
        if kind is bool:
            if not isinstance(value, bool):
                raise ValueError(f"{name} must be true or false")
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)) or (kind is int and int(value) != value):
            raise ValueError(f"{name} must be a {kind.__name__}")
        if not low <= value <= high:
            raise ValueError(f"{name} must be between {low} and {high}")
        merged[name] = kind(value)
    return dict(sorted(merged.items()))


def _train_seasons(value):
    if value == "all":
        return "all"
    if isinstance(value, int) and not isinstance(value, bool) and value >= 1:
        return value  # the most recent N seasons before each test season
    if isinstance(value, list) and value and all(isinstance(s, str) for s in value):
        if config.FINAL_SEASON in value:
            raise ValueError(f"The final season {config.FINAL_SEASON} cannot be used for training choices")
        return sorted(set(value))
    raise ValueError('train_seasons must be "all", a positive number of recent seasons, or a list of seasons')


def _test_seasons(value) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(s, str) for s in value):
        raise ValueError("test_seasons must be a list of seasons")
    seasons = sorted(set(value))
    if config.FINAL_SEASON in seasons:
        raise ValueError(f"The final season {config.FINAL_SEASON} is reserved and cannot be a test season")
    bad = [s for s in seasons if s not in config.WALK_FORWARD_SEASONS]
    if bad:
        raise ValueError(f"Unknown test season(s): {', '.join(bad)}. Allowed: {', '.join(config.WALK_FORWARD_SEASONS)}")
    if len(seasons) < config.MIN_TEST_SEASONS:
        raise ValueError(f"Use at least {config.MIN_TEST_SEASONS} test seasons")
    return seasons


# ---------------------------------------------------------------- models

def build_model(cfg: dict):
    """A fresh, unfitted estimator for a normalized config (fixed seeds)."""
    if cfg["position_specific"]:
        return PositionSpecificModel(cfg)
    return _single_model(cfg)


def _single_model(cfg: dict):
    from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
    from sklearn.dummy import DummyRegressor
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder

    model = cfg["model"]
    if model == "median":
        return DummyRegressor(strategy="median")
    if model == "previous_value":
        return PreviousValueRegressor()

    params = dict(cfg["hyperparameters"])
    log_target = params.pop("log_target", False)
    if model == "random_forest":
        from sklearn.ensemble import RandomForestRegressor
        estimator = RandomForestRegressor(random_state=config.SEED, n_jobs=-1, **params)
    else:
        from xgboost import XGBRegressor
        estimator = XGBRegressor(objective="reg:squarederror", tree_method="hist",
                                 random_state=config.SEED, n_jobs=4, **params)
    if log_target:
        estimator = TransformedTargetRegressor(regressor=estimator, func=np.log1p, inverse_func=np.expm1)

    numeric = [f for f in cfg["features"] if f not in config.CATEGORICAL]
    categorical = [f for f in cfg["features"] if f in config.CATEGORICAL]
    transformers = []
    if numeric:
        transformers.append(("numeric", SimpleImputer(strategy="median", keep_empty_features=True), numeric))
    if categorical:
        transformers.append(("categorical", Pipeline([
            ("imputer", SimpleImputer(strategy="constant", fill_value="unknown", keep_empty_features=True)),
            ("encoder", OneHotEncoder(handle_unknown="ignore")),
        ]), categorical))
    return Pipeline([("preprocessing", ColumnTransformer(transformers)), ("model", estimator)])


class PositionSpecificModel:
    """One model per listed position; positions with too few rows use a pooled model."""

    def __init__(self, cfg: dict):
        self.cfg = {**cfg, "position_specific": False}

    def fit(self, X: pd.DataFrame, y):
        y = np.asarray(y, dtype=float)
        self.pooled_ = _single_model(self.cfg).fit(X, y)
        self.models_ = {}
        for position, rows in X.groupby("position").indices.items():
            if len(rows) >= config.MIN_POSITION_ROWS:
                self.models_[position] = _single_model(self.cfg).fit(X.iloc[rows], y[rows])
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        predictions = self.pooled_.predict(X).astype(float)
        for position, rows in X.groupby("position").indices.items():
            if position in self.models_:
                predictions[rows] = self.models_[position].predict(X.iloc[rows])
        return predictions


# ---------------------------------------------------------------- running

@dataclass
class ExperimentRun:
    """Results of one experiment. `predictions` holds one row per test observation."""
    id: str
    config: dict
    predictions: pd.DataFrame          # walk-forward test rows: row_id, season, player_id, actual, predicted, ...
    final_predictions: pd.DataFrame    # the final season, for confirmation only
    models: dict = field(default_factory=dict, repr=False)  # season -> fitted model (for feature importance)

    def to_record(self) -> dict:
        """Config plus results, as saved to research/experiments/<id>.json."""
        from research.analysis import breakdowns, metrics, per_season
        return {
            "id": self.id,
            "config": self.config,
            "walk_forward": {**metrics(self.predictions), "per_season": per_season(self.predictions)},
            "final_holdout": {
                "season": config.FINAL_SEASON, **metrics(self.final_predictions),
                "note": "Reported for confirmation only; never used to choose models or verdicts.",
            },
            "breakdowns": breakdowns(self.predictions),
        }


def training_rows(data: pd.DataFrame, test_season: str, train_seasons) -> pd.DataFrame:
    """Rows a model may learn from when predicting `test_season`.

    Only seasons before the test season, excluding the final season, and only rows
    whose target valuation was already observed by the test season's feature cutoff.
    """
    test_cutoff = data.loc[data["season"] == test_season, "feature_cutoff_date"].min()
    earlier = data[(data["season"] < test_season) & (data["season"] != config.FINAL_SEASON)]
    if isinstance(train_seasons, int):
        allowed = sorted(earlier["season"].unique())[-train_seasons:]
        earlier = earlier[earlier["season"].isin(allowed)]
    elif isinstance(train_seasons, list):
        earlier = earlier[earlier["season"].isin(train_seasons)]
    return earlier[earlier["valuation_date"] <= test_cutoff]


def run_experiment(raw_config: dict, data: pd.DataFrame) -> ExperimentRun:
    """Train and test a config walk-forward over its test seasons, then on the final season."""
    cfg = normalize_config(raw_config)
    columns = FEATURES + ["position"]
    parts, models = [], {}
    for season in cfg["test_seasons"] + [config.FINAL_SEASON]:
        test = data[data["season"] == season]
        train = training_rows(data, season, cfg["train_seasons"])
        if test.empty or train.empty:
            raise ValueError(f"No {'test' if test.empty else 'training'} rows for season {season}")
        model = build_model(cfg).fit(train[columns], train[TARGET])
        predicted = np.maximum(0, model.predict(test[columns]))
        models[season] = model
        parts.append(pd.DataFrame({
            "row_id": test.index, "season": season, "player_id": test["player_id"].to_numpy(),
            "actual": test[TARGET].to_numpy(dtype=float), "predicted": predicted,
            "position": test["position"].to_numpy(), "league": test["league"].to_numpy(),
            "age": test["age_at_season_start"].to_numpy(dtype=float),
        }))
    every = pd.concat(parts, ignore_index=True)
    is_final = every["season"] == config.FINAL_SEASON
    return ExperimentRun(
        id=experiment_id(cfg), config=cfg,
        predictions=every[~is_final].reset_index(drop=True),
        final_predictions=every[is_final].reset_index(drop=True),
        models=models,
    )


def save_experiment(record: dict, directory=None) -> None:
    directory = directory or config.EXPERIMENTS_DIR
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{record['id']}.json").write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
