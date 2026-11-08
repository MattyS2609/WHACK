"""Shared names for pipeline outputs, valuation features and recruitment inputs."""
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent
CLEANED_PLAYERS_PATH = DATA_DIR / "cleaned_players.csv"
VALUATION_TRAINING_PATH = DATA_DIR / "processed" / "valuation_training.csv"
CURRENCY = "EUR"

# The project's domestic leagues (ADR 0002): the top five plus the Eredivisie.
# Every league list in the code derives from this one.
DOMESTIC_LEAGUES = {
    "GB1": "Premier League",
    "ES1": "La Liga",
    "IT1": "Serie A",
    "L1": "Bundesliga",
    "FR1": "Ligue 1",
    "NL1": "Eredivisie",
}
# Continental and international competitions kept for cross-competition context only.
CONTEXT_COMPETITIONS = ("CL", "EL", "USC", "FIWC", "EURO")
VALUATION_FEATURES = ("age_at_season_start", "minutes_played", "goals", "assists")
VALUATION_TARGET = "next_market_value_in_eur"
VALUATION_DATE = "valuation_date"
FEATURE_CUTOFF = "feature_cutoff_date"

# Current profile fields support recruitment, never historical valuation training.
PLAYER_COLUMNS = {
    "player_id": "player_id", "name": "name", "age": "age_at_season_start",
    "position": "sub_position", "broad_position": "position",
    "club": "current_club_name", "league": None, "season": "season_start_year",
    "minutes_played": "minutes_played", "goals": "goals", "assists": "assists",
    "market_value": "market_value_in_eur",
}
