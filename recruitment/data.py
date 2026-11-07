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


def current_players(players: pd.DataFrame) -> pd.DataFrame:
    """Return one row per active player: their latest season, skipping unusable rows.

    Drops rows missing any config.REQUIRED_COLUMNS, keeps each player's most recent
    season, then keeps only players active within config.RECENT_SEASONS of the newest
    season in the data (so retired players don't appear under their old clubs).
    """
    col = config.COLUMNS
    season = col["season"]
    usable = players.dropna(subset=[col[name] for name in config.REQUIRED_COLUMNS])
    latest = usable.sort_values(season).drop_duplicates(col["player_id"], keep="last")
    if latest.empty:
        return latest
    newest = latest[season].max()
    return latest[latest[season] > newest - config.RECENT_SEASONS]
