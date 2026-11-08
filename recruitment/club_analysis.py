"""Analyses a club's squad and identifies positional needs.

Interface (used by GET /clubs and GET /clubs/{id}/needs):

    analyse_club("Arsenal")

returns

    {
        "club": "Arsenal",
        "positions": [  # one entry per config.POSITIONS, in that order
            {"position": "Defensive Midfield", "players": 1, "names": ["..."], "average_age": 33.0,
             "need_level": "high",  # "high", "medium" or "none"
             "reasons": ["Only 1 player (2 needed)", "Average age 33.0"]},
        ],
        "needs": ["Left-Back", "Defensive Midfield"],  # positions needing players, most urgent first
    }

A position is judged on depth (config.SQUAD_DEPTH_NEEDED), age (config.AGEING_AVERAGE_AGE)
and goals + assists per 90 compared with every player in that position (skipped for
config.OUTPUT_NOT_JUDGED). No players, or two or more problems, is a high need; one is medium.
"""

import pandas as pd

from recruitment import config
from recruitment.data import current_players, load_players
from recruitment.scoring import per_90, percentile

COL = config.COLUMNS


def analyse_club(club: str, players: pd.DataFrame | None = None) -> dict:
    """Return the squad breakdown by position and the positions the club most needs.

    Raises ValueError if the club has no players in the dataset.
    """
    current = current_players(load_players() if players is None else players)
    squad = current[current[COL["club"]] == club]
    if squad.empty:
        raise ValueError(f"Unknown club {club!r}: no players found for it")

    by_position = current.groupby(COL["position"])
    positions = [
        _assess(
            position,
            squad[squad[COL["position"]] == position],
            by_position.get_group(position) if position in by_position.groups else squad.iloc[0:0],
        )
        for position in config.POSITIONS
    ]
    urgent = sorted(
        (p for p in positions if p["need_level"] != "none"),
        key=lambda p: (p["need_level"] != "high", -len(p["reasons"]), p["players"]),
    )
    return {"club": club, "positions": positions, "needs": [p["position"] for p in urgent]}


def list_clubs(players: pd.DataFrame | None = None, clubs: pd.DataFrame | None = None) -> list[str]:
    """Clubs available to select (for GET /clubs), sorted: current clubs in the project's six leagues."""
    from recruitment.scope import in_scope_players, load_clubs

    current = current_players(load_players() if players is None else players)
    current = in_scope_players(current, load_clubs() if clubs is None else clubs)
    return sorted(str(club) for club in current[COL["club"]].dropna().unique())


def _assess(position: str, group: pd.DataFrame, pool: pd.DataFrame) -> dict:
    """Judge one position in the squad (`group`) against every player there (`pool`)."""
    needed = config.SQUAD_DEPTH_NEEDED.get(position, 1)
    count = len(group)
    reasons = []

    if count == 0:
        if needed > 0:
            reasons.append("No players")
        average_age = None
    else:
        if count < needed:
            reasons.append(f"Only {count} player{'' if count == 1 else 's'} ({needed} needed)")
        average_age = round(float(group[COL["age"]].mean()), 1)
        if average_age >= config.AGEING_AVERAGE_AGE:
            reasons.append(f"Average age {average_age}")
        if position not in config.OUTPUT_NOT_JUDGED:
            stats = config.PERFORMANCE_STATS
            rank = float(percentile(per_90(group, stats), per_90(pool, stats)).mean())
            if rank <= config.WEAKNESS_AT:
                rate = float(per_90(group, stats, floor=0).mean())
                reasons.append(
                    f"Low output: {rate:.2f} {' + '.join(stats)} per 90, "
                    f"better than only {round(rank)}% of players at {position}"
                )

    no_players = count == 0 and needed > 0
    return {
        "position": position,
        "players": count,
        "names": [str(n) for n in group[COL["name"]]],
        "average_age": average_age,
        "need_level": "none" if not reasons else "high" if no_players or len(reasons) >= 2 else "medium",
        "reasons": reasons,
    }
