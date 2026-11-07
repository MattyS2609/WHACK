"""Loads the player dataset that the recruitment engine works from."""

import warnings
from pathlib import Path

import pandas as pd

from recruitment import config


def load_players(path: Path | str | None = None) -> pd.DataFrame:
    """Return the player dataset as a DataFrame.

    Uses `path` if given. Otherwise uses Developer 1's data/cleaned_players.csv,
    falling back to the made-up fixture (with a warning) while that file is
    missing or empty.
    """
    if path is None:
        path = config.PLAYERS_CSV
        if not path.exists() or path.stat().st_size == 0:
            warnings.warn(
                f"{path} is missing or empty; using sample fixture data instead.",
                stacklevel=2,
            )
            path = config.FIXTURE_CSV

    return pd.read_csv(path)


def latest_season(players: pd.DataFrame) -> pd.DataFrame:
    """Keep only each player's most recent season, so nobody is counted twice."""
    col = config.COLUMNS
    return players.sort_values(col["season"]).drop_duplicates(col["player_id"], keep="last")
