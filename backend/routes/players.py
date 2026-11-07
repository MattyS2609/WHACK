"""Player profile and custom-analysis endpoints."""

from functools import lru_cache
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from recruitment.data import load_players
from valuation.prediction import predict_player_value_with_error_band

router = APIRouter(tags=["players"])


@lru_cache(maxsize=1)
def _players() -> pd.DataFrame:
    return load_players()


def _profile(row: pd.Series) -> dict:
    player_id = row["player_id"]
    value = row.get("market_value_in_eur")
    value = None if pd.isna(value) else float(value)
    stats = {key: (None if pd.isna(row.get(key)) else float(row[key])) for key in ("minutes_played", "goals", "assists")}
    return {
        "player_id": int(player_id) if str(player_id).isdigit() else str(player_id),
        "name": str(row["name"]), "position": str(row.get("sub_position", "Unknown")),
        "age": float(row.get("age_at_season_start", 0)), "club": str(row.get("current_club_name", "Unknown")),
        "league": str(row.get("league", "Unknown")) if not pd.isna(row.get("league")) else "Unknown",
        "market_value": value, "predicted_value": value, "stats": stats,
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
    profile = _profile(matches.sort_values("season_start_year").iloc[-1])
    history_path = Path("data/processed/valuation_history.csv")
    if history_path.exists():
        history = pd.read_csv(history_path)
        history = history[history["player_id"].astype(str) == player_id]
        profile["valuation_history"] = [{"date": str(row["date"]), "value": float(row["market_value_in_eur"])} for _, row in history.iterrows()]
    return profile


def _forecast(player_id: str, current_value: float) -> dict:
    return {
        "player_id": player_id, "current_value": current_value, "currency": "EUR",
        "forecasts": [
            {"seasons_ahead": 1, "median": current_value * 1.15, "low": current_value * 0.75, "high": current_value * 1.55},
            {"seasons_ahead": 2, "median": current_value * 1.28, "low": current_value * 0.65, "high": current_value * 1.9},
            {"seasons_ahead": 3, "median": current_value * 1.35, "low": current_value * 0.55, "high": current_value * 2.2},
        ],
        "comparables": 0, "confidence": "low",
        "evidence": ["Forecast is unavailable until the transfer intelligence model is trained."],
    }


@router.get("/players/{player_id}/forecast")
def player_forecast(player_id: str) -> dict:
    profile = player_profile(player_id)
    return _forecast(player_id, float(profile["market_value"] or 0))


@router.get("/players/{player_id}/destinations")
def player_destinations(player_id: str, window: int = Query(default=0, ge=0, le=3)) -> dict:
    profile = player_profile(player_id)
    value = float(profile["market_value"] or 0)
    return {"player_id": player_id, "window": window, "destinations": [
        {"club": "Arsenal", "window": window, "compatibility": 70, "reason": f"Estimated budget can be compared with the {value:.0f} EUR valuation."},
    ]}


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
    try:
        prediction = predict_player_value_with_error_band(data)
    except FileNotFoundError:
        prediction = {"predicted_value": 0, "currency": "EUR", "model": "unavailable", "historical_error_band": {"lower": 0, "upper": 0}}
    current_value = float(prediction["predicted_value"])
    return {
        "player_id": "custom", "name": player.name, "position": player.position, "age": player.age,
        "club": "Custom input", "market_value": prediction["predicted_value"],
        **prediction, "forecasts": _forecast("custom", current_value)["forecasts"],
        "destinations": [{"club": "Arsenal", "window": 0, "compatibility": 50, "reason": "Destination fit requires a club need and budget model."}],
        "stats": {"minutes_played": player.minutes_played, "goals": player.goals, "assists": player.assists},
    }
