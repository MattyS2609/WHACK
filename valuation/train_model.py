"""Train and evaluate valuation models on historical EUR snapshots."""
import argparse
import hashlib
import json
from importlib.metadata import version
from pathlib import Path

from .config import ARTIFACT_VERSION, DEFAULT_DATA_PATH, MODEL_PATH, PLAYER_ID_COLUMN, TARGET_COLUMN, TIME_COLUMN


def metrics(actual, predicted, players):
    """Measure EUR error plus scale-relative and equally weighted per-player error."""
    import numpy as np
    import pandas as pd
    actual, predicted = np.asarray(actual, dtype=float), np.asarray(predicted, dtype=float)
    if not len(actual):
        return None
    if not np.isfinite(actual).all() or not np.isfinite(predicted).all():
        raise ValueError("Cannot evaluate non-finite targets or predictions")
    errors = np.abs(actual - predicted)
    denominator = np.abs(actual).sum()
    return {
        "rows": len(actual), "players": int(pd.Series(players).nunique()),
        "mae_eur": float(errors.mean()),
        "rmse_eur": float(np.sqrt(np.mean((actual - predicted) ** 2))),
        "wape_percent": float(100 * errors.sum() / denominator) if denominator else None,
        "player_balanced_mae_eur": float(pd.DataFrame({"id": list(players), "error": errors}).groupby("id").error.mean().mean()),
    }


def build_candidates():
    """Give each candidate its own training-only imputer and fixed model settings."""
    import numpy as np
    from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
    from sklearn.dummy import DummyRegressor
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder
    from .models import PreviousValueRegressor
    from xgboost import XGBRegressor
    from .config import NUMERIC_FEATURES, CATEGORICAL_FEATURES

    def pipeline(model):
        preprocessing = ColumnTransformer([
            ("numeric", SimpleImputer(strategy="median", keep_empty_features=True), list(NUMERIC_FEATURES)),
            ("categorical", Pipeline([
                ("imputer", SimpleImputer(strategy="constant", fill_value="unknown", keep_empty_features=True)),
                ("encoder", OneHotEncoder(handle_unknown="ignore")),
            ]), list(CATEGORICAL_FEATURES)),
        ])
        return Pipeline([("preprocessing", preprocessing), ("model", model)])

    return {
        "MedianBaseline": pipeline(DummyRegressor(strategy="median")),
        "PreviousValueBaseline": PreviousValueRegressor(),
        "RandomForest": pipeline(RandomForestRegressor(n_estimators=100, min_samples_leaf=2, random_state=42, n_jobs=1)),
        "XGBoost": pipeline(XGBRegressor(n_estimators=100, max_depth=4, learning_rate=.05,
                                          objective="reg:squarederror", tree_method="hist", random_state=42, n_jobs=1)),
        # Predeclared variants are selected on validation MAE, not on final-test scores.
        "XGBoostRegularized": pipeline(XGBRegressor(n_estimators=250, max_depth=3, learning_rate=.03,
            min_child_weight=5, reg_lambda=5, subsample=.8, colsample_bytree=.8,
            objective="reg:absoluteerror", tree_method="hist", random_state=42, n_jobs=1)),
        "XGBoostLog": pipeline(TransformedTargetRegressor(
            regressor=XGBRegressor(n_estimators=200, max_depth=4, learning_rate=.05,
                objective="reg:squarederror", tree_method="hist", random_state=42, n_jobs=1),
            func=np.log1p, inverse_func=np.expm1)),
    }


def train_model(data_path: Path, model_path: Path = MODEL_PATH, report_path: Path | None = None, max_horizon_days: int = 365):
    # Fail clearly even on machines where dependencies have not yet been installed.
    data_path, model_path = Path(data_path), Path(model_path)
    if not data_path.is_file() or data_path.stat().st_size == 0:
        raise ValueError(f"Cleaned dataset is missing or empty: {data_path}")
    import joblib
    import numpy as np
    from .data import FEATURES, chronological_split, load_data

    report_path = Path(report_path) if report_path else model_path.with_suffix(".evaluation.json")
    if len({data_path.resolve(), model_path.resolve(), report_path.resolve()}) != 3:
        raise ValueError("Input data, model and report paths must be distinct")
    if not 1 <= max_horizon_days <= 365:
        raise ValueError("max_horizon_days must be between 1 and 365")
    frame = load_data(data_path)
    original_rows = len(frame)
    # This is a cohort restriction/diagnostic, NEVER a feature known at inference.
    frame["prediction_horizon_days"] = (frame[TIME_COLUMN] - frame["feature_cutoff_date"]).dt.days
    frame = frame[frame.prediction_horizon_days <= max_horizon_days].copy()
    train, validation, test = chronological_split(frame)
    candidates = build_candidates()
    validation_results = {}
    for name, pipeline in candidates.items():
        pipeline.fit(train[FEATURES], train[TARGET_COLUMN])
        predictions = np.maximum(0, pipeline.predict(validation[FEATURES]))
        validation_results[name] = metrics(validation[TARGET_COLUMN], predictions, validation[PLAYER_ID_COLUMN])
    # Model selection uses validation only; final-test labels never choose a winner.
    selected = min(validation_results, key=lambda name: validation_results[name]["mae_eur"])
    # Export the exact training-only fit evaluated here. No silent refit on test data.
    pipeline = candidates[selected]
    predictions = np.maximum(0, pipeline.predict(test[FEATURES]))
    seen = test[PLAYER_ID_COLUMN].isin(train[PLAYER_ID_COLUMN])
    split_summary = {}
    for name, part in [("train", train), ("validation", validation), ("test", test)]:
        split_summary[name] = {
            "rows": len(part), "players": int(part[PLAYER_ID_COLUMN].nunique()),
            "start": part[TIME_COLUMN].min().isoformat(), "end": part[TIME_COLUMN].max().isoformat(),
            "players_seen_in_train": int(part.loc[part[PLAYER_ID_COLUMN].isin(train[PLAYER_ID_COLUMN]), PLAYER_ID_COLUMN].nunique()) if name != "train" else None,
        }
    from .evaluation import error_breakdowns
    validation_predictions = np.maximum(0, pipeline.predict(validation[FEATURES]))
    error_radius = float(np.quantile(np.abs(validation[TARGET_COLUMN] - validation_predictions), .9))
    previous_predictions = candidates["PreviousValueBaseline"].predict(test[FEATURES])
    report = {
        "selected_model": selected, "selection_metric": "validation mae_eur", "currency": "EUR",
        "source": str(data_path.resolve()), "source_sha256": hashlib.sha256(data_path.read_bytes()).hexdigest(),
        "features": FEATURES, "splits": split_summary,
        "max_horizon_days": max_horizon_days,
        "excluded_by_horizon": original_rows - len(frame),
        "previous_value_coverage": {name: float(part.previous_market_value_in_eur.notna().mean())
            for name, part in [("train", train), ("validation", validation), ("test", test)]},
        "validation_error_radius_eur": error_radius,
        "validation_error_radius_note": "90th percentile absolute validation error; descriptive only, not a calibrated prediction interval",
        "test_previous_value_baseline": metrics(test[TARGET_COLUMN], previous_predictions, test[PLAYER_ID_COLUMN]),
        "test_breakdowns": error_breakdowns(test, predictions),
        "missing_values": {key: int(value) for key, value in frame[FEATURES].isna().sum().items()},
        "validation": validation_results,
        "test": metrics(test[TARGET_COLUMN], predictions, test[PLAYER_ID_COLUMN]),
        "test_seen_players": metrics(test.loc[seen, TARGET_COLUMN], predictions[seen], test.loc[seen, PLAYER_ID_COLUMN]),
        "test_unseen_players": metrics(test.loc[~seen, TARGET_COLUMN], predictions[~seen], test.loc[~seen, PLAYER_ID_COLUMN]),
        "versions": {name: version(name) for name in ["pandas", "scikit-learn", "xgboost", "joblib", "numpy"]},
        "limitations": [
            "Feature cutoff dates are validated but source provenance cannot be verified automatically.",
            "Estimates the next recorded market value within 365 days after a season snapshot, not a live quote.",
            "Current club and position labels are excluded; competition identity comes from historical domestic appearances.",
            "Repeated observations are correlated; player-balanced MAE is reported, not independence-based confidence intervals.",
            "Small chronological windows may give unstable estimates. No accuracy threshold is guaranteed.",
            "Negative predictions are clipped to zero consistently in evaluation and serving.",
            "Model is fitted on training dates only; validation selects it and test evaluates it without refitting.",
        ],
    }
    artifact = {"schema_version": ARTIFACT_VERSION, "pipeline": pipeline, "features": FEATURES,
                "model": selected, "currency": "EUR", "metadata": report}
    model_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, model_path)
    report_path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA_PATH)
    parser.add_argument("--model", type=Path, default=MODEL_PATH)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--max-horizon-days", type=int, default=365,
                        help="Restrict evaluation to labels within this many days after cutoff (1-365)")
    args = parser.parse_args()
    try:
        report = train_model(args.data, args.model, args.report, args.max_horizon_days)
    except (ValueError, OSError, ImportError) as error:
        parser.exit(1, f"Training failed: {error}\n")
    print(f"Saved {report['selected_model']} to {args.model}")


if __name__ == "__main__":
    main()
