"""Recruitment engine: club needs analysis and player recommendations (Developer 3).

Public interface:
    recommend_players(requirements) -> dict
    analyse_club(club) -> dict
"""

from recruitment.club_analysis import analyse_club
from recruitment.recruitment_engine import recommend_players

__all__ = ["recommend_players", "analyse_club"]
