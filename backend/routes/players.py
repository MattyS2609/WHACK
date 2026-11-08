"""Player profile and custom-analysis endpoints."""

from functools import lru_cache
import re
import unicodedata
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from recruitment import analyse_custom_profile
from recruitment.data import current_players, load_players
from recruitment.scope import in_scope_players, latest_clubs, load_clubs
from data.contracts import DATA_DIR
from valuation.serving import value_custom_profile, value_player

# Absolute, so profiles keep their history whatever directory the API is started from.
VALUATION_HISTORY_PATH = DATA_DIR / "processed" / "valuation_history.csv"

router = APIRouter(tags=["players"])


@lru_cache(maxsize=1)
def _all_players() -> pd.DataFrame:
    """Every player-season, for forecasts and destinations."""
    return load_players()


@lru_cache(maxsize=1)
def _players() -> pd.DataFrame:
    """Each active player's latest season, for search and profiles."""
    return current_players(_all_players())


@lru_cache(maxsize=1)
def _clubs() -> pd.DataFrame:
    """Developer 1's club table, for league scope and each club's current league."""
    return load_clubs()


SEARCH_LIMIT = 50


UNAVAILABLE = {"predicted_value": None, "currency": "EUR", "model": "unavailable", "historical_error_band": None}


def _prediction(row: pd.Series) -> dict:
    """The selected model's value from the player's serving row (previous valuation and its date)."""
    return value_player(row["player_id"]) or UNAVAILABLE


def _profile(row: pd.Series) -> dict:
    player_id = row["player_id"]
    value = row.get("market_value_in_eur")
    value = None if pd.isna(value) else float(value)
    stats = {key: (None if pd.isna(row.get(key)) else float(row[key])) for key in ("minutes_played", "goals", "assists")}
    prediction = _prediction(row)
    return {
        "player_id": int(player_id) if str(player_id).isdigit() else str(player_id),
        "name": str(row["name"]), "position": str(row.get("sub_position", "Unknown")),
        "age": float(row.get("age_at_season_start", 0)), "club": str(row.get("current_club_name", "Unknown")),
        "league": _club_league(row),
        "market_value": value, **prediction, "stats": stats,
        "valuation_history": [],
    }


def _club_league(row: pd.Series) -> str:
    """The current club's league from the club table, else the league of the player's latest season."""
    clubs = _clubs()
    if "league" in clubs and not clubs.empty:
        latest = latest_clubs(clubs)
        if "current_club_id" in row and "club_id" in latest and pd.notna(row.get("current_club_id")):
            match = latest[latest["club_id"].astype(str) == str(row["current_club_id"]).removesuffix(".0")]
        else:
            match = latest[latest["club_name"] == row.get("current_club_name")]
        if not match.empty and pd.notna(match.iloc[0]["league"]):
            return str(match.iloc[0]["league"])
    league = row.get("league")
    return "Unknown" if league is None or pd.isna(league) else str(league)


def _fold(text: str) -> str:
    """Lower-case text without accents, so "kokcu" matches "Kökçü"."""
    return "".join(c for c in unicodedata.normalize("NFKD", str(text)) if not unicodedata.combining(c)).casefold()


def _season_stats(player_id: str) -> list[dict]:
    """Minutes, goals, assists and end-of-season value for every season in the data, oldest first."""
    frame = _all_players()
    rows = frame[frame["player_id"].astype(str) == str(player_id)].sort_values("season_start_year")
    value_column = "historical_market_value_in_eur" if "historical_market_value_in_eur" in rows else "market_value_in_eur"

    def plain(value):
        return None if pd.isna(value) else float(value)

    return [{"season": str(row.get("season", row["season_start_year"])), "age": plain(row.get("age_at_season_start")),
             "minutes_played": plain(row.get("minutes_played")), "goals": plain(row.get("goals")),
             "assists": plain(row.get("assists")), "season_value": plain(row.get(value_column))}
            for row in rows.to_dict("records")]


def _match_tier(name: str, query: str) -> int | None:
    """0: the full name; 1: a word of the name starts with the query; 2: the query is inside the name."""
    if name == query:
        return 0
    if any(word.startswith(query) for word in re.split(r"[\s\-'.]+", name)) or name.startswith(query):
        return 1
    return 2 if query in name else None


@router.get("/players")
def search_players(search: str = Query(default="", max_length=100)) -> list[dict]:
    """Players for the player valuation list: at most 50, from the six leagues only.

    Who: active players (a season in the last two) whose current club is in one of
    the project's leagues, the same rule as club recruitment.
    Empty search: the most valuable players by current market value.
    Search (case- and accent-insensitive): full-name matches, then names with a word
    starting with the query, then names containing it; higher market value first
    within each group.
    """
    frame = in_scope_players(_players(), _clubs()).drop_duplicates("player_id")
    value = pd.to_numeric(frame["market_value_in_eur"], errors="coerce").fillna(0)
    query = " ".join(_fold(search).split())
    if query:
        tiers = frame["name"].map(lambda name: _match_tier(" ".join(_fold(name).split()), query))
        frame, value, tiers = frame[tiers.notna()], value[tiers.notna()], tiers[tiers.notna()]
        order = pd.DataFrame({"tier": tiers, "value": -value}).sort_values(["tier", "value"], kind="stable").index
    else:
        order = (-value).sort_values(kind="stable").index
    return [_profile(row) for _, row in frame.loc[order].head(SEARCH_LIMIT).iterrows()]


@router.get("/players/{player_id}")
def player_profile(player_id: str) -> dict:
    frame = _players()
    matches = frame[frame["player_id"].astype(str) == player_id]
    if matches.empty:
        raise HTTPException(status_code=404, detail=f"Player {player_id} was not found")
    profile = _profile(matches.iloc[0])
    profile["season_stats"] = _season_stats(player_id)
    profile["valuation_history"] = _valuation_history(player_id)
    return profile


def _valuation_history(player_id: str) -> list[dict]:
    """Every recorded valuation for the player, oldest first; empty if the file is missing."""
    path = Path(VALUATION_HISTORY_PATH)
    if not path.is_file():
        return []
    stat = path.stat()
    return _history_by_player(str(path), stat.st_mtime_ns, stat.st_size).get(str(player_id), [])


@lru_cache(maxsize=1)
def _history_by_player(path: str, modified_ns: int, size: int) -> dict[str, list[dict]]:
    """The valuation history grouped by player, loaded once per file version (mtime and size)."""
    history = pd.read_csv(path, usecols=["player_id", "date", "market_value_in_eur"]).sort_values("date", kind="stable")
    return {str(pid): [{"date": str(date), "value": float(value)}
                       for date, value in zip(group["date"], group["market_value_in_eur"])]
            for pid, group in history.groupby("player_id", sort=False)}


class CustomPlayer(BaseModel):
    name: str = Field(default="Custom player", min_length=1)
    age: float = Field(gt=0, lt=100)
    position: str = Field(examples=["Central Midfield"], description="One of GET /positions")
    minutes_played: float | None = Field(default=None, ge=0)
    goals: float | None = Field(default=None, ge=0)
    assists: float | None = Field(default=None, ge=0)
    previous_value: float | None = Field(default=None, ge=0, description="Last known market value, EUR")
    previous_valuation_date: str | None = Field(default=None, description="ISO date of previous_value")


@router.post("/custom-player/analyse")
def analyse_custom_player(player: CustomPlayer) -> dict:
    """Value, 1-3 season forecast and destinations (windows 0-2) for a player not in the data.

    With `previous_value` the selected model is used; without it a labelled
    statistics-only model estimates the value. Forecasts start from that estimate.
    """
    data = player.model_dump()
    try:
        valuation = value_custom_profile(data)
        analysis = analyse_custom_profile({**data, "market_value": valuation["predicted_value"]},
                                          players=_all_players())
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    windows = analysis["destinations"]
    return {
        "player_id": "custom", "name": player.name, "position": player.position, "age": player.age,
        "club": "Custom input", "market_value": None, **valuation,
        "stats": {"minutes_played": player.minutes_played, "goals": player.goals, "assists": player.assists},
        "forecast": analysis["forecast"], "forecasts": analysis["forecast"]["forecasts"],
        "destinations": windows[0]["destinations"], "destination_windows": windows,
    }
