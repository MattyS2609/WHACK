"""Player profile and custom-analysis endpoints."""

from functools import lru_cache
import unicodedata
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from recruitment import analyse_custom_profile
from recruitment.data import current_players, load_players
from valuation.serving import value_custom_profile, value_player

router = APIRouter(tags=["players"])


@lru_cache(maxsize=1)
def _all_players() -> pd.DataFrame:
    """Every player-season, for forecasts and destinations."""
    return load_players()


@lru_cache(maxsize=1)
def _players() -> pd.DataFrame:
    """Each active player's latest season, for search and profiles."""
    return current_players(_all_players())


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
        "league": str(row.get("league", "Unknown")) if not pd.isna(row.get("league")) else "Unknown",
        "market_value": value, **prediction, "stats": stats,
        "valuation_history": [],
    }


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


@router.get("/players")
def search_players(search: str = Query(default="", max_length=100)) -> list[dict]:
    """Up to 50 active players whose name contains `search`, ignoring case and accents."""
    frame = _players()
    query = _fold(search)
    mask = frame["name"].map(_fold).str.contains(query, regex=False, na=False) if query else pd.Series(True, index=frame.index)
    return [_profile(row) for _, row in frame.loc[mask].drop_duplicates("player_id").head(50).iterrows()]


@router.get("/players/{player_id}")
def player_profile(player_id: str) -> dict:
    frame = _players()
    matches = frame[frame["player_id"].astype(str) == player_id]
    if matches.empty:
        raise HTTPException(status_code=404, detail=f"Player {player_id} was not found")
    profile = _profile(matches.iloc[0])
    profile["season_stats"] = _season_stats(player_id)
    history_path = Path("data/processed/valuation_history.csv")
    if history_path.exists():
        history = pd.read_csv(history_path)
        history = history[history["player_id"].astype(str) == player_id].sort_values("date")
        profile["valuation_history"] = [{"date": str(row["date"]), "value": float(row["market_value_in_eur"])} for _, row in history.iterrows()]
    return profile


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
