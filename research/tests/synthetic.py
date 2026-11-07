"""Seeded random TEST DATA ONLY; no real football observations or valuations.

Builds rows in the same shape research.data.load_research_data returns, across the
real season labels, so the walk-forward protocol can be tested quickly.
"""

import numpy as np
import pandas as pd

from valuation.data import FEATURES

SEASONS = [f"{year}/{str(year + 1)[-2:]}" for year in range(2014, 2025)]


def synthetic_frame(players: int = 60, seed: int = 7, goal_effect: float = 0.04) -> pd.DataFrame:
    """Values drift with age and goals plus noise. `goal_effect=0` removes the learnable signal."""
    rng = np.random.default_rng(seed)
    rows = []
    for player in range(players):
        age = int(rng.integers(17, 30))
        value = float(rng.uniform(0.5e6, 20e6))
        position = ["Attack", "Midfield", "Defender", "Goalkeeper"][player % 4]
        league = ["GB1", "ES1", "L1"][player % 3]
        previous = None
        for season in SEASONS:
            start = int(season[:4])
            minutes = int(rng.integers(300, 3200))
            goals = int(rng.integers(0, 20)) if position != "Goalkeeper" else 0
            assists = int(rng.integers(0, 10))
            growth = np.exp(0.03 * (25 - age) + goal_effect * goals + rng.normal(0, 0.1))
            target = max(25_000.0, value * growth)
            cutoff = pd.Timestamp(f"{start + 1}-06-30", tz="UTC")
            rows.append({
                "player_id": f"TEST-{player}", "season": season,
                "age_at_season_start": age, "minutes_played": minutes, "goals": goals, "assists": assists,
                "previous_market_value_in_eur": value,
                "previous_valuation_age_days": 30.0,
                "previous_season_minutes_played": previous["minutes"] if previous else np.nan,
                "previous_season_goals": previous["goals"] if previous else np.nan,
                "previous_season_assists": previous["assists"] if previous else np.nan,
                "minutes_change": minutes - previous["minutes"] if previous else np.nan,
                "goals_change": goals - previous["goals"] if previous else np.nan,
                "assists_change": assists - previous["assists"] if previous else np.nan,
                "historical_domestic_competition_id": league,
                "feature_cutoff_date": cutoff,
                "valuation_date": cutoff + pd.Timedelta(days=int(rng.integers(5, 300))),
                "next_market_value_in_eur": target,
                "position": position, "league": league,
            })
            previous = {"minutes": minutes, "goals": goals, "assists": assists}
            value, age = target, age + 1
    frame = pd.DataFrame(rows)
    missing = set(FEATURES) - set(frame)
    assert not missing, missing
    return frame
