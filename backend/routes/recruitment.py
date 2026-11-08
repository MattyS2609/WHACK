"""Recruitment endpoints (Developer 3): clubs, needs, recommendations, forecasts and destinations.

Thin HTTP layer over the recruitment package; all logic lives in recruitment/.
See recruitment/INTEGRATION.md for response shapes.
"""

from functools import lru_cache

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from recruitment import analyse_club, config, forecast_player_value, recommend_destinations, recommend_players
from recruitment.club_analysis import list_clubs
from recruitment.data import load_players

router = APIRouter(tags=["recruitment"])


@lru_cache(maxsize=1)
def _load_once() -> pd.DataFrame:
    return load_players()


def get_players() -> pd.DataFrame:
    """The player dataset, loaded on first use and reused. Restart the server to pick up new data."""
    return _load_once()


class RecommendationRequest(BaseModel):
    club: str = Field(min_length=1, examples=["Northbridge FC"])
    position: str = Field(examples=["Defensive Midfield"])
    budget: float = Field(gt=0, description="EUR, compared against predicted value", examples=[15_000_000])
    max_age: int | None = Field(default=None, gt=0, examples=[25])
    preferred_attributes: list[str] = Field(default_factory=list, examples=[["goals"]])
    weights: dict[str, float] | None = Field(
        default=None, description="Overrides for performance, tactical_fit, value_for_money, age_potential"
    )


@router.get("/positions")
def positions() -> list[str]:
    """Position labels accepted by /recommendations."""
    return config.POSITIONS


@router.get("/clubs")
def clubs(players: pd.DataFrame = Depends(get_players)) -> list[str]:
    """Club names, sorted."""
    return list_clubs(players)


@router.get("/clubs/{club}/needs")
def club_needs(club: str, players: pd.DataFrame = Depends(get_players)) -> dict:
    """Squad breakdown by position and the positions the club most needs. `club` is the club name."""
    try:
        return analyse_club(club, players)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.post("/recommendations")
def recommendations(request: RecommendationRequest, players: pd.DataFrame = Depends(get_players)) -> dict:
    """Ranked shortlist of players meeting the request, with scores and explanations.

    404 if `club` is not one of GET /clubs (clubs in the project's six leagues).
    """
    if request.club not in list_clubs(players):
        raise HTTPException(status_code=404, detail=f"Unknown club {request.club!r}; choose one from GET /clubs")
    try:
        return recommend_players(request.model_dump(exclude_none=True), players)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/players/{player_id}/forecast")
def player_forecast(player_id: int, players: pd.DataFrame = Depends(get_players)) -> dict:
    """Median, low and high value 1-3 seasons ahead; `status` is "insufficient_data" without a recent season."""
    try:
        return forecast_player_value(player_id, players=players)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/players/{player_id}/destinations")
def player_destinations(player_id: int, window: int = 0, players: pd.DataFrame = Depends(get_players)) -> dict:
    """Clubs ranked by compatibility now (window=0) or at the next one or two windows."""
    try:
        return recommend_destinations(player_id, window, players=players)
    except ValueError as error:
        raise HTTPException(status_code=422 if "window" in str(error) else 404, detail=str(error)) from error
