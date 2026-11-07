
"""Public market-value prediction interface. Load only trusted model artifacts."""

from collections.abc import Mapping
from functools import lru_cache
import math
import os
from pathlib import Path
from typing import Any

from .config import ARTIFACT_VERSION, MODEL_PATH


@lru_cache(maxsize=2)
def _load_artifact(path: str, modified_ns: int, size: int):
    """Load and validate a trusted model artifact.

    File metadata is used for cache invalidation, not security verification.
    """
    import joblib
    from .data import FEATURES

    # joblib uses pickle internally. Only load trusted files.
    artifact = joblib.load(path)

    if (
        not isinstance(artifact, dict)
        or artifact.get("schema_version") != ARTIFACT_VERSION
        or artifact.get("features") != FEATURES
        or artifact.get("currency") != "EUR"
        or not isinstance(artifact.get("model"), str)
        or not callable(getattr(artifact.get("pipeline"), "predict", None))
    ):
        raise ValueError(
            "Unsupported valuation artifact; "
            "retrain with valuation.train_model"
        )

    return artifact


def _get_artifact():
    """Retrieve the current model artifact, using the cache when possible."""
    path = Path(
        os.environ.get("VALUATION_MODEL_PATH", MODEL_PATH)
    ).resolve()

    try:
        stat = path.stat()
    except FileNotFoundError as exc:
        raise FileNotFoundError(
            "No trained valuation model is available; "
            "run python -m valuation.train_model first"
        ) from exc

    if not path.is_file() or stat.st_size == 0:
        raise FileNotFoundError(
            "No trained valuation model is available; "
            "run python -m valuation.train_model first"
        )

    return _load_artifact(
        str(path),
        stat.st_mtime_ns,
        stat.st_size,
    )


def _predict(player_data: Mapping[str, Any], artifact: dict) -> float:
    """Predict a non-negative market value using the fitted pipeline."""
    import pandas as pd
    from .data import feature_frame

    if not isinstance(player_data, Mapping) or not player_data:
        raise ValueError(
            "player_data must be a non-empty mapping of player attributes"
        )

    # feature_frame must construct the same features used in training.
    # Extra input keys are excluded by the feature construction logic.
    row = feature_frame(pd.DataFrame([dict(player_data)]))

    prediction = artifact["pipeline"].predict(row)
    value = float(prediction[0])

    if not math.isfinite(value):
        raise ValueError("Model returned a non-finite market value")

    return max(0.0, value)


def predict_player_value(
    player_data: Mapping[str, Any],
) -> dict[str, Any]:
    """Return predicted_value, currency and model.

    Unknown feature values may be None. Preprocessing uses the same
    fitted pipeline as training.
    """
    if not isinstance(player_data, Mapping) or not player_data:
        raise ValueError(
            "player_data must be a non-empty mapping of player attributes"
        )

    artifact = _get_artifact()
    value = _predict(player_data, artifact)

    return {
        "predicted_value": value,
        "currency": "EUR",
        "model": artifact["model"],
    }


def predict_player_value_with_error_band(
    player_data: Mapping[str, Any],
) -> dict[str, Any]:
    """Return prediction with a descriptive historical error band.

    The radius is the selected model's 90th-percentile absolute
    validation error. It is NOT a calibrated prediction interval.

    Validation was also used for model selection, and observations
    may be dependent, so individual coverage is not guaranteed.
    """
    if not isinstance(player_data, Mapping) or not player_data:
        raise ValueError(
            "player_data must be a non-empty mapping of player attributes"
        )

    # Load once: prediction and error band use the same artifact.
    artifact = _get_artifact()
    value = _predict(player_data, artifact)

    metadata = artifact.get("metadata")

    if not isinstance(metadata, dict):
        raise ValueError("Model artifact contains invalid metadata")

    try:
        radius = float(metadata["validation_error_radius_eur"])
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise ValueError(
            "Model artifact is missing a valid validation error radius"
        ) from exc

    if not math.isfinite(radius) or radius < 0:
        raise ValueError(
            "Validation error radius must be finite and non-negative"
        )

    return {
        "predicted_value": value,
        "currency": "EUR",
        "model": artifact["model"],
        "historical_error_band": {
            "lower": max(0.0, value - radius),
            "upper": value + radius,
            "note": (
                "Descriptive validation-error band; "
                "no guaranteed individual coverage"
            ),
        },
    }
