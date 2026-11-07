"""Test helpers that build player data using the dataset's real column names."""

import pandas as pd

from recruitment import config


def make_players(*rows, position="Defensive Midfield"):
    """Build players from (player_id, age, minutes, goals, assists, predicted_value) tuples.

    Columns are named via config.COLUMNS, so tests survive dataset column renames.
    market_value equals predicted_value.
    """
    logical = ["player_id", "age", "minutes_played", "goals", "assists", "predicted_value"]
    df = pd.DataFrame(rows, columns=logical).assign(market_value=lambda d: d["predicted_value"], position=position)
    col = config.COLUMNS
    return df.rename(columns={k: col[k] for k in df.columns if k in col and col[k]})
