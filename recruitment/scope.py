"""Which clubs and players club recruitment covers: the project's six domestic leagues
(Premier League, La Liga, Serie A, Bundesliga, Ligue 1, Eredivisie; config.LEAGUES).

A club's league is its latest season's league in Developer 1's club table
(`data/processed/clubs.csv`). Players count when their current club is in scope.
If the club table has no league information (the in-memory mock), or describes none of
the players' clubs (a different dataset), scope cannot be judged and nothing is filtered.
"""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd

from recruitment import config

COL = config.COLUMNS


def load_clubs(path: Path | str | None = None) -> pd.DataFrame:
    """Developer 1's club table, or a clearly-labelled mock (no leagues) until it exists."""
    from recruitment.data import current_players, load_players

    candidate = path or os.environ.get("RECRUITMENT_CLUBS_CSV") or (config.REPO_ROOT / "data" / "processed" / "clubs.csv")
    if Path(candidate).exists() and Path(candidate).stat().st_size:
        return pd.read_csv(candidate)
    players = current_players(load_players())
    rows = []
    for club, group in players.groupby(COL["club"]):
        value = pd.to_numeric(group[COL["market_value"]], errors="coerce").sum()
        rows.append({"club_name": club, "season_start_year": group[COL["season"]].max(),
                     "estimated_budget_eur": value * 0.5,
                     "median_signing_age": group[COL["age"]].median(),
                     "median_signing_fee_eur": value / max(len(group), 1)})
    return pd.DataFrame(rows)


def has_leagues(clubs: pd.DataFrame | None) -> bool:
    return clubs is not None and not clubs.empty and "league" in clubs


def latest_clubs(clubs: pd.DataFrame) -> pd.DataFrame:
    """Each club's latest season row (one per club_id, or per name without IDs)."""
    key = "club_id" if "club_id" in clubs else "club_name"
    return clubs.sort_values("season_start_year").drop_duplicates(key, keep="last")


def in_scope_clubs(clubs: pd.DataFrame) -> pd.DataFrame:
    """Latest rows of clubs whose latest league is one of config.LEAGUES (all clubs without league data)."""
    latest = latest_clubs(clubs)
    return latest[latest["league"].isin(config.LEAGUES)] if has_leagues(clubs) else latest


def in_scope_players(players: pd.DataFrame, clubs: pd.DataFrame | None) -> pd.DataFrame:
    """Players whose current club is in scope, matched on club ID when both tables have it, else on name."""
    if not has_leagues(clubs):
        return players
    latest, scoped = latest_clubs(clubs), in_scope_clubs(clubs)
    if "current_club_id" in players and "club_id" in latest:
        keys = players["current_club_id"].astype(str).str.replace(r"\.0$", "", regex=True)
        known, allowed = set(latest["club_id"].astype(str)), set(scoped["club_id"].astype(str))
    else:
        keys = players[COL["club"]]
        known, allowed = set(latest["club_name"]), set(scoped["club_name"])
    if not keys.isin(known).any():
        return players
    return players[keys.isin(allowed)]
