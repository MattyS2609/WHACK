"""Loads the leak-checked valuation snapshots used by every experiment."""

import hashlib
from pathlib import Path

import pandas as pd

from research import config
from valuation.data import load_data


def load_research_data(training_path: Path | str = config.TRAINING_PATH,
                       players_path: Path | str = config.PLAYERS_PATH) -> pd.DataFrame:
    """Return validated snapshots with `position` and `league` labels for grouping.

    Validation (cutoff strictly before target date, EUR, no duplicates) comes from
    valuation.data.load_data. `position` is the player's listed profile position,
    used only to group rows and split position-specific models, never as a feature.
    """
    frame = load_data(Path(training_path))
    profiles = pd.read_csv(players_path, usecols=["player_id", "position"], dtype={"player_id": str})
    positions = profiles.dropna(subset=["position"]).drop_duplicates("player_id").set_index("player_id")["position"]
    frame["position"] = frame["player_id"].map(positions).fillna("Unknown").astype(str)
    frame["league"] = frame["historical_domestic_competition_id"].fillna("unknown").astype(str)
    # Nothing after the final season exists for any purpose.
    return frame[frame["season"] <= config.FINAL_SEASON].reset_index(drop=True)


def file_sha256(path: Path | str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
