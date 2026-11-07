"""Local data contract assumptions, documented in valuation/README.md."""

from pathlib import Path

VALUATION_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_PATH = VALUATION_DIR.parent / "data" / "cleaned_players.csv"
MODEL_PATH = VALUATION_DIR / "saved_model.joblib"

TARGET_COLUMN = "market_value"
PLAYER_ID_COLUMN = "player_id"
TIME_COLUMN = "valuation_date"
CURRENCY = "EUR"

# Explicit allowlist: IDs, dates, target values and transfer fees are not features.
NUMERIC_FEATURES = ("age", "minutes_played", "goals", "assists")
CATEGORICAL_FEATURES = ("position", "league", "club")
