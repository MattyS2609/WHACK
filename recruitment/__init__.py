"""Recruitment engine: club needs, player recommendations, forecasts and destinations (Developer 3).

Public interface (shapes in recruitment/INTEGRATION.md):
    recommend_players(requirements) -> dict
    analyse_club(club) -> dict
    forecast_player_value(player_id, horizons) -> dict
    recommend_destinations(player_id, window) -> dict
    analyse_custom_profile(profile) -> dict
"""

from recruitment.club_analysis import analyse_club
from recruitment.custom_profile import analyse_custom_profile
from recruitment.destinations import recommend_destinations
from recruitment.forecasting import forecast_player_value
from recruitment.recruitment_engine import recommend_players

__all__ = ["recommend_players", "analyse_club", "forecast_player_value", "recommend_destinations",
           "analyse_custom_profile"]
