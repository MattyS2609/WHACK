"""Player profile and custom-analysis endpoints."""

from functools import lru_cache
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from recruitment.data import current_players, load_players
from valuation.prediction import predict_player_value_with_error_band

router = APIRouter(tags=["players"])


@lru_cache(maxsize=1)
def _players() -> pd.DataFrame:
    return current_players(load_players())


def _prediction(row: pd.Series) -> dict:
    data = row.to_dict()
    data["age_at_season_start"] = row.get("age_at_season_start")
    return predict_player_value_with_error_band(data)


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


@router.get("/players")
def search_players(search: str = Query(default="", max_length=100)) -> list[dict]:
    frame = _players()
    mask = frame["name"].astype(str).str.contains(search, case=False, na=False) if search else pd.Series(True, index=frame.index)
    return [_profile(row) for _, row in frame.loc[mask].drop_duplicates("player_id").head(50).iterrows()]


@router.get("/players/{player_id}")
def player_profile(player_id: str) -> dict:
    frame = _players()
    matches = frame[frame["player_id"].astype(str) == player_id]
    if matches.empty:
        raise HTTPException(status_code=404, detail=f"Player {player_id} was not found")
    profile = _profile(matches.iloc[0])
    history_path = Path("data/processed/valuation_history.csv")
    if history_path.exists():
        history = pd.read_csv(history_path)
        history = history[history["player_id"].astype(str) == player_id].sort_values("date")
        profile["valuation_history"] = [{"date": str(row["date"]), "value": float(row["market_value_in_eur"])} for _, row in history.iterrows()]
    return profile


class CustomPlayer(BaseModel):
    name: str = Field(default="Custom player", min_length=1)
    age: float = Field(gt=0, lt=100)
    position: str = "Unknown"
    minutes_played: float | None = Field(default=None, ge=0)
    goals: float | None = Field(default=None, ge=0)
    assists: float | None = Field(default=None, ge=0)


@router.post("/custom-player/analyse")
def analyse_custom_player(player: CustomPlayer) -> dict:
    data = player.model_dump()
    prediction = predict_player_value_with_error_band(data)
    return {
        "player_id": "custom", "name": player.name, "position": player.position, "age": player.age,
        "club": "Custom input", "market_value": None,
        **prediction,
        "stats": {"minutes_played": player.minutes_played, "goals": player.goals, "assists": player.assists},
    }
