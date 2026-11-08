"""Research protocol settings: seasons, allowed models and features, statistics.

Changing anything here changes what every verdict means, so change it before a
run, never after looking at results.
"""

from pathlib import Path

from data.contracts import CLEANED_PLAYERS_PATH, DATA_DIR
from valuation.config import CATEGORICAL_FEATURES, NUMERIC_FEATURES

RESEARCH_DIR = Path(__file__).resolve().parent
EXPERIMENTS_DIR = RESEARCH_DIR / "experiments"
SUBMITTED_DIR = RESEARCH_DIR / "hypotheses"
HISTORY_DIR = RESEARCH_DIR / "history"
REPORTS_DIR = RESEARCH_DIR / "reports"
REPORT_JSON = REPORTS_DIR / "latest.json"
REPORT_MD = REPORTS_DIR / "latest.md"

TRAINING_PATH = DATA_DIR / "processed" / "valuation_training_enriched.csv"
PLAYERS_PATH = CLEANED_PLAYERS_PATH

# Walk-forward test seasons (each trained only on earlier information) and one
# final season that is reported for confirmation but never used for any choice.
WALK_FORWARD_SEASONS = ["2020/21", "2021/22", "2022/23", "2023/24"]
FINAL_SEASON = "2024/25"
MIN_TEST_SEASONS = 3

SEED = 42
BOOTSTRAP_SAMPLES = 2000
PERMUTATIONS = 2000
ALPHA = 0.05
MAX_BATCH = 6  # hypotheses per batch request
SEASON_WIN_SHARE = 2 / 3  # challenger must win at least this share of test seasons

# Features a config may use. "previous_value" is accepted as shorthand.
ALLOWED_FEATURES = list(NUMERIC_FEATURES) + list(CATEGORICAL_FEATURES)
CATEGORICAL = set(CATEGORICAL_FEATURES)
FEATURE_ALIASES = {"previous_value": "previous_market_value_in_eur"}
PERFORMANCE_FEATURES = ["age_at_season_start", "minutes_played", "goals", "assists"]

# Model name -> allowed hyperparameters with (type, minimum, maximum).
MODELS = {
    "median": {},
    "previous_value": {},
    "random_forest": {
        "n_estimators": (int, 10, 500),
        "max_depth": (int, 1, 50),
        "min_samples_leaf": (int, 1, 100),
        "log_target": (bool, None, None),
    },
    "xgboost": {
        "n_estimators": (int, 10, 1000),
        "max_depth": (int, 1, 12),
        "learning_rate": (float, 0.001, 1.0),
        "min_child_weight": (float, 0.0, 100.0),
        "subsample": (float, 0.1, 1.0),
        "colsample_bytree": (float, 0.1, 1.0),
        "reg_lambda": (float, 0.0, 100.0),
        "log_target": (bool, None, None),
    },
}
LEARNING_MODELS = {"random_forest", "xgboost"}

# Defaults match Developer 2's predeclared candidates in valuation/train_model.py.
DEFAULT_HYPERPARAMETERS = {
    "random_forest": {"n_estimators": 100, "min_samples_leaf": 2, "log_target": False},
    "xgboost": {"n_estimators": 100, "max_depth": 4, "learning_rate": 0.05, "log_target": False},
}

# Position-specific models fall back to the pooled model below this many training rows.
MIN_POSITION_ROWS = 200
