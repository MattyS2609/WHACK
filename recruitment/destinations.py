"""Transfer destination recommendations using observable club and player data."""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd

from recruitment import config
from recruitment.club_analysis import analyse_club
from recruitment.data import current_players, load_players
from recruitment.forecasting import forecast_player_value


def load_clubs(path: Path | str | None = None) -> pd.DataFrame:
    """Load Developer 1's club table, or a clearly-labelled mock until it arrives."""
    candidate = path or os.environ.get("RECRUITMENT_CLUBS_CSV") or (config.REPO_ROOT / "data" / "processed" / "clubs.csv")
    if Path(candidate).exists() and Path(candidate).stat().st_size:
        return pd.read_csv(candidate)
    players = current_players(load_players())
    rows = []
    for club, group in players.groupby(config.COLUMNS["club"]):
        value = pd.to_numeric(group[config.COLUMNS["market_value"]], errors="coerce").sum()
        rows.append({"club_name": club, "season_start_year": group[config.COLUMNS["season"]].max(),
                     "estimated_budget_eur": value * 0.5,
                     "median_signing_age": group[config.COLUMNS["age"]].median(),
                     "median_signing_fee_eur": value / max(len(group), 1)})
    return pd.DataFrame(rows)


def recommend_destinations(player_id: int, window: int = 0) -> dict:
    """Rank clubs by affordability, positional need, profile fit, and development fit."""
    if window not in (0, 1, 2):
        raise ValueError("window must be 0, 1 or 2")
    players = current_players(load_players())
    rows = players[players[config.COLUMNS["player_id"]] == player_id]
    if rows.empty:
        raise ValueError(f"Unknown player {player_id}")
    player = rows.iloc[0]
    value = float(player[config.COLUMNS["market_value"]])
    forecast = forecast_player_value(player_id) if window else None
    if forecast:
        value = next(item["median"] for item in forecast["forecasts"] if item["seasons_ahead"] == window)
    clubs = load_clubs()
    name_col = "club_name" if "club_name" in clubs else config.COLUMNS["club"]
    destinations = []
    for club_name, club in clubs.sort_values(name_col).groupby(name_col, sort=False):
        if str(club_name) == str(player[config.COLUMNS["club"]]):
            continue
        latest = club.sort_values("season_start_year").iloc[-1]
        budget = _number(latest.get("estimated_budget_eur"))
        affordability = min(100.0, budget / value * 100) if value > 0 else 0
        try:
            need = analyse_club(str(club_name), players)
            need_row = next(item for item in need["positions"] if item["position"] == player[config.COLUMNS["position"]])
            need_score = {"high": 100, "medium": 65, "none": 20}[need_row["need_level"]]
            need_reason = f"{need_row['need_level']} need for {player[config.COLUMNS['position']]} ({'; '.join(need_row['reasons']) or 'no flagged shortage'})"
        except ValueError:
            need_score, need_reason = 0, "no squad-need data available"
        age = _number(latest.get("median_signing_age"))
        profile = max(0.0, 100 - abs(age - float(player[config.COLUMNS["age"]])) * 10) if age else 50
        development = max(0.0, 100 - float(player[config.COLUMNS["age"]]) * 2.5)
        score = 0.35 * affordability + 0.30 * need_score + 0.20 * profile + 0.15 * development
        destinations.append({
            "club": str(club_name), "compatibility_score": round(score),
            "score_breakdown": {"affordability": round(affordability), "positional_need": round(need_score),
                                "profile_fit": round(profile), "development_fit": round(development)},
            "reasons": [
                f"Estimated budget {_money(budget)} versus {_money(value)} player value",
                need_reason,
                f"Recruitment median age is {age:g}; player age is {int(player[config.COLUMNS['age']])}",
            ],
        })
    destinations.sort(key=lambda item: (-item["compatibility_score"], item["club"]))
    return {"player_id": int(player_id), "window": window, "currency": config.CURRENCY,
            "destinations": destinations}


def _number(value) -> float:
    return float(value) if pd.notna(value) else 0.0


def _money(value: float) -> str:
    return f"EUR {value:,.0f}"
