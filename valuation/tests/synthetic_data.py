"""Seeded random TEST DATA ONLY; no real football observations or valuations."""
import numpy as np
import pandas as pd


def random_testing_frame(seed=42, players_per_date=60):
    rng = np.random.default_rng(seed)
    rows = []
    for month in range(1, 11):
        for player in range(players_per_date):
            age = int(rng.integers(18, 35))
            minutes = int(rng.integers(0, 3000))
            goals = int(rng.integers(0, 25))
            assists = int(rng.integers(0, 15))
            # Deliberately learnable relationship, with small random noise.
            value = max(0, 500000 + goals * 500000 + assists * 200000
                        + minutes * 1000 + (35 - age) * 100000 + rng.normal(0, 30000))
            rows.append({
                "testing_data_only": True,
                "player_id": f"TEST-{player if month < 9 else player + 30}",
                "valuation_date": f"2024-{month:02d}-20",
                "feature_cutoff_date": f"2024-{month:02d}-01",
                "currency": "EUR", "next_market_value_in_eur": value,
                "age_at_season_start": age, "minutes_played": minutes, "goals": goals, "assists": assists,
                "position": rng.choice(["Forward", "Midfielder", "Defender"]),
                "league": "SYNTHETIC TEST LEAGUE",
                "club": f"TEST CLUB {rng.integers(0, 5)}",
            })
    return pd.DataFrame(rows)
