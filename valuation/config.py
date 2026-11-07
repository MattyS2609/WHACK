"""Valuation uses the canonical pipeline contract in data/contracts.py."""
from data.contracts import VALUATION_FEATURES, VALUATION_TARGET, VALUATION_TRAINING_PATH

from pathlib import Path

VALUATION_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_PATH = VALUATION_TRAINING_PATH
MODEL_PATH = VALUATION_DIR / "saved_model.joblib"

TARGET_COLUMN = VALUATION_TARGET
PLAYER_ID_COLUMN = "player_id"
TIME_COLUMN = "valuation_date"
CURRENCY = "EUR"

# Explicit allowlist: IDs, dates, target values and transfer fees are not features.
from .features import OPTIONAL_NUMERIC_FEATURES, CATEGORICAL_FEATURES

BASE_FEATURES = VALUATION_FEATURES
NUMERIC_FEATURES = BASE_FEATURES + OPTIONAL_NUMERIC_FEATURES
ARTIFACT_VERSION = 3  # Historical features change the fitted preprocessing contract.
