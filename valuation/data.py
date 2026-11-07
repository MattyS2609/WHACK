"""Validate historical snapshots and normalize the shared feature allowlist."""
import numpy as np
import pandas as pd

from .config import CATEGORICAL_FEATURES, NUMERIC_FEATURES, PLAYER_ID_COLUMN, TARGET_COLUMN, TIME_COLUMN

FEATURES = list(NUMERIC_FEATURES + CATEGORICAL_FEATURES)


def feature_frame(frame):
    """Select the shared allowlist and normalize types identically for fit and predict."""
    # Backward-compatible public input alias; CSV training uses canonical names.
    if "age" in frame and "age_at_season_start" not in frame:
        frame = frame.rename(columns={"age": "age_at_season_start"})
    elif "age" in frame and "age_at_season_start" in frame:
        old = pd.to_numeric(frame["age"], errors="raise")
        new = pd.to_numeric(frame["age_at_season_start"], errors="raise")
        if not (old.eq(new) | (old.isna() & new.isna())).all():
            raise ValueError("Conflicting age and age_at_season_start values")
    missing = sorted(set(FEATURES) - set(frame.columns))
    if missing:
        raise ValueError(f"Missing feature columns: {', '.join(missing)}")
    result = frame[FEATURES].copy()
    for name in NUMERIC_FEATURES:
        result[name] = pd.to_numeric(result[name], errors="raise").astype(float)
        present = result[name].dropna()
        if not np.isfinite(present).all() or (present < 0).any():
            raise ValueError(f"{name} must contain finite non-negative numbers or missing values")
    for name in CATEGORICAL_FEATURES:
        # Preserve categorical dtype even when every value is missing.
        result[name] = result[name].map(lambda value: np.nan if pd.isna(value) else str(value)).astype(object)
    return result


def load_data(path):
    """Reject incompatible CSVs before fitting; dates describe when labels were observed."""
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError(f"Cleaned dataset is missing or empty: {path}")
    frame = pd.read_csv(path, dtype={PLAYER_ID_COLUMN: str})
    required = set(FEATURES + [PLAYER_ID_COLUMN, TARGET_COLUMN, TIME_COLUMN, "currency", "feature_cutoff_date"])
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"Missing dataset columns: {', '.join(missing)}")
    if frame.empty:
        raise ValueError("Dataset contains no observations")
    if frame[PLAYER_ID_COLUMN].isna().any() or frame[PLAYER_ID_COLUMN].str.strip().eq("").any():
        raise ValueError("player_id must be present on every observation")
    if not frame["currency"].eq("EUR").all():
        raise ValueError("All targets must be in EUR; currency conversion is not implicit")
    for column in [TIME_COLUMN, "feature_cutoff_date"]:
        frame[column] = pd.to_datetime(frame[column], errors="raise", utc=True).dt.normalize()
        if frame[column].isna().any():
            raise ValueError(f"{column} cannot be missing")
    if not (frame["feature_cutoff_date"] < frame[TIME_COLUMN]).all():
        raise ValueError("feature_cutoff_date must be strictly before valuation_date")
    if frame.duplicated([PLAYER_ID_COLUMN, TIME_COLUMN]).any():
        raise ValueError("Duplicate player/date observations; resolve these upstream")
    target = pd.to_numeric(frame[TARGET_COLUMN], errors="raise").astype(float)
    if not np.isfinite(target).all() or (target < 0).any():
        raise ValueError(f"{TARGET_COLUMN} must contain finite non-negative targets")
    frame[TARGET_COLUMN] = target
    frame[FEATURES] = feature_frame(frame)
    return frame.sort_values(TIME_COLUMN).reset_index(drop=True)


def chronological_split(frame):
    """Keep each target date in one window; percentages count dates, not rows.

    Players can recur across windows because the intended task predicts later
    observations. The report separately measures previously unseen players.
    """
    dates = sorted(frame[TIME_COLUMN].unique())
    if len(dates) < 3:
        raise ValueError("Need at least three distinct valuation dates for chronological evaluation")
    train_end = min(max(1, int(len(dates) * .6)), len(dates) - 2)
    validation_end = min(max(train_end + 1, int(len(dates) * .8)), len(dates) - 1)
    return tuple(frame[frame[TIME_COLUMN].isin(group)].copy() for group in
                 (dates[:train_end], dates[train_end:validation_end], dates[validation_end:]))
