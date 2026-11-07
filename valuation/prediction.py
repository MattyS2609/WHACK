"""Public market-value prediction interface. Load only trusted model artifacts."""
from collections.abc import Mapping
from functools import lru_cache
import math
import os
from pathlib import Path
from typing import Any

from .config import ARTIFACT_VERSION, MODEL_PATH


@lru_cache(maxsize=2)
def _load_artifact(path, modified_ns, size):
    import joblib
    from .data import FEATURES
    artifact = joblib.load(path)
    if (not isinstance(artifact, dict) or artifact.get("schema_version") != ARTIFACT_VERSION
            or artifact.get("features") != FEATURES or artifact.get("currency") != "EUR"
            or not isinstance(artifact.get("model"), str)
            or not hasattr(artifact.get("pipeline"), "predict")):
        raise ValueError("Unsupported valuation artifact; retrain with valuation.train_model")
    return artifact


def predict_player_value(player_data: Mapping[str, Any]) -> dict[str, Any]:
    """Return predicted_value, currency and model; None is allowed for unknown features.

    VALUATION_MODEL_PATH optionally selects a trusted artifact. Extra input keys
    are excluded. Preprocessing uses exactly the pipeline fitted during training.
    """
    if not isinstance(player_data, Mapping) or not player_data:
        raise ValueError("player_data must be a non-empty mapping of player attributes")
    path = Path(os.environ.get("VALUATION_MODEL_PATH", MODEL_PATH)).resolve()
    if not path.is_file() or path.stat().st_size == 0:
        raise FileNotFoundError("No trained valuation model is available; run python -m valuation.train_model first")
    stat = path.stat()
    artifact = _load_artifact(str(path), stat.st_mtime_ns, stat.st_size)
    import pandas as pd
    from .data import feature_frame
    row = feature_frame(pd.DataFrame([dict(player_data)]))
    value = float(artifact["pipeline"].predict(row)[0])
    if not math.isfinite(value):
        raise ValueError("Model returned a non-finite market value")
    return {"predicted_value": max(0.0, value), "currency": "EUR", "model": artifact["model"]}


def predict_player_value_with_error_band(player_data: Mapping[str, Any]) -> dict[str, Any]:
    """Optional descriptive band; not a calibrated confidence/prediction interval.

    The radius is the selected model's 90th-percentile absolute validation error.
    Validation also selected the model, and temporal/player dependence means there
    is no guaranteed coverage for this player. The standard three-key API is unchanged.
    """
    result = predict_player_value(player_data)
    path = Path(os.environ.get("VALUATION_MODEL_PATH", MODEL_PATH)).resolve()
    stat = path.stat()
    artifact = _load_artifact(str(path), stat.st_mtime_ns, stat.st_size)
    radius = float(artifact["metadata"]["validation_error_radius_eur"])
    result["historical_error_band"] = {
        "lower": max(0.0, result["predicted_value"] - radius),
        "upper": result["predicted_value"] + radius,
        "note": "Descriptive validation-error band; no guaranteed individual coverage",
    }
    return result
