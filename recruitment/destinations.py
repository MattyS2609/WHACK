"""Transfer destination recommendations using observable club and player data.

Compatibility = 0.35 affordability + 0.30 positional need + 0.20 recruitment-profile
fit + 0.15 development fit, each 0-100. Budgets are estimates from past spending.
"""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd

from recruitment import config
from recruitment.club_analysis import analyse_club
from recruitment.data import current_players, load_players
from recruitment.forecasting import Forecaster

COL = config.COLUMNS
WINDOWS = (0, 1, 2)
DESTINATION_WEIGHTS = {"affordability": 0.35, "positional_need": 0.30, "profile_fit": 0.20, "development_fit": 0.15}
NEED_SCORES = {"high": 100, "medium": 65, "none": 20}


def load_clubs(path: Path | str | None = None) -> pd.DataFrame:
    """Load Developer 1's club table, or a clearly-labelled mock until it arrives."""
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


def recommend_destinations(player_id: int, window: int = 0, players: pd.DataFrame | None = None,
                           clubs: pd.DataFrame | None = None) -> dict:
    """Rank clubs for a player now (window 0) or at the next one or two windows.

    Windows 1 and 2 use the forecast median value for that many seasons ahead.
    Raises ValueError for an unknown player or window. A player without a recent
    season, or without a forecast for the window, gets `status: "insufficient_data"`.
    """
    if window not in WINDOWS:
        raise ValueError("window must be 0, 1 or 2")
    players = load_players() if players is None else players
    forecaster = Forecaster(players)
    latest = forecaster.latest(player_id)  # raises ValueError for unknown players
    active = current_players(players)
    rows = active[active[COL["player_id"]] == player_id]
    if rows.empty:
        return _insufficient(player_id, window, f"Latest season in the data is "
                             f"{int(latest['season'])}/{str(int(latest['season']) + 1)[-2:]}; "
                             "destinations are only ranked for players with a recent season")
    player = rows.iloc[0]
    value = float(latest["value"])
    if window:
        forecast = forecaster.forecast(player_id, horizons=(window,))
        if not forecast["forecasts"]:
            return _insufficient(player_id, window, forecast["evidence"][-1])
        value = float(forecast["forecasts"][0]["median"])
    profile = {"position": player[COL["position"]], "age": float(player[COL["age"]]), "club": player[COL["club"]]}
    return {"player_id": int(player_id), "window": window, "currency": config.CURRENCY, "status": "ok",
            "destinations": rank_clubs(profile, value, active, load_clubs() if clubs is None else clubs)}


def rank_clubs(player: dict, value: float, squads: pd.DataFrame, clubs: pd.DataFrame,
               analyses: dict | None = None) -> list[dict]:
    """Score every recently active club for one player profile, best first.

    `player` needs `position` and `age`; its `club` (if any) is excluded. `squads`
    holds current players, used for each club's positional need. Pass the same
    `analyses` dict across calls to reuse club analyses.
    """
    analyses = {} if analyses is None else analyses
    destinations = []
    for club in recent_clubs(clubs).to_dict("records"):
        name = str(club["club_name"])
        if name == str(player.get("club")):
            continue
        budget = _number(club.get("estimated_budget_eur"))
        need_score, need_reason = _need(name, player["position"], squads, analyses)
        signing_age = _number(club.get("median_signing_age"))
        scores = {
            "affordability": min(100.0, budget / value * 100) if value > 0 else 0.0,
            "positional_need": need_score,
            "profile_fit": max(0.0, 100 - abs(signing_age - player["age"]) * 10) if signing_age else 50.0,
            "development_fit": max(0.0, 100 - player["age"] * 2.5),
        }
        destinations.append({
            "club": name,
            "compatibility_score": round(sum(DESTINATION_WEIGHTS[k] * v for k, v in scores.items())),
            "score_breakdown": {k: round(v) for k, v in scores.items()},
            "reasons": [
                f"Estimated budget {_money(budget)} versus {_money(value)} player value",
                need_reason,
                f"Recruitment median age is {signing_age:g}; player age is {int(player['age'])}"
                if signing_age else "No recent signings to compare ages with",
            ],
        })
    return sorted(destinations, key=lambda item: (-item["compatibility_score"], item["club"]))


def recent_clubs(clubs: pd.DataFrame) -> pd.DataFrame:
    """Each club's latest season row, keeping only clubs seen in the last RECENT_SEASONS seasons."""
    if clubs.empty:
        return clubs
    key = "club_id" if "club_id" in clubs else "club_name"
    latest = clubs.sort_values("season_start_year").drop_duplicates(key, keep="last")
    newest = latest["season_start_year"].max()
    return latest[latest["season_start_year"] > newest - config.RECENT_SEASONS].sort_values("club_name")


def _need(club: str, position: str, squads: pd.DataFrame, analyses: dict) -> tuple[float, str]:
    try:
        if club not in analyses:
            analyses[club] = analyse_club(club, squads)
        analysis = analyses[club]
        row = next(item for item in analysis["positions"] if item["position"] == position)
    except (ValueError, StopIteration):
        return 0.0, "no squad-need data available"
    reasons = "; ".join(row["reasons"]) or "no flagged shortage"
    return float(NEED_SCORES[row["need_level"]]), f"{row['need_level']} need for {position} ({reasons})"


def _insufficient(player_id: int, window: int, reason: str) -> dict:
    return {"player_id": int(player_id), "window": window, "currency": config.CURRENCY,
            "status": "insufficient_data", "reason": reason, "destinations": []}


def _number(value) -> float:
    return float(value) if pd.notna(value) else 0.0


def _money(value: float) -> str:
    return f"EUR {value:,.0f}"
