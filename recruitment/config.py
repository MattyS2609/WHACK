"""Settings for the recruitment engine, kept in one place so they are easy to tune.

COLUMNS follows Developer 1's schema (data/SCHEMA.md on the data-pipeline branch).
If their columns change, update COLUMNS here rather than editing names throughout the code.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# Real dataset from Developer 1, and a small made-up dataset to build against meanwhile.
PLAYERS_CSV = REPO_ROOT / "data" / "cleaned_players.csv"
FIXTURE_CSV = Path(__file__).resolve().parent / "tests" / "fixtures" / "sample_players.csv"

# Logical name -> column name in Developer 1's CSV. None = column not available.
COLUMNS = {
    "player_id": "player_id",
    "name": "name",
    "age": "age_at_season_start",
    "position": "sub_position",           # specific, e.g. "Defensive Midfield"; used for matching
    "broad_position": "position",         # e.g. "Midfield"; passed to Developer 2's model
    "club": "current_club_name",
    "league": None,                       # not in Developer 1's dataset yet
    "season": "season_start_year",        # numeric, used to pick each player's latest season
    "minutes_played": "minutes_played",
    "goals": "goals",
    "assists": "assists",
    "market_value": "market_value_in_eur",  # current Transfermarkt valuation (not a transfer fee)
}

# Rows missing any of these are skipped, since filtering and scoring can't use them.
REQUIRED_COLUMNS = ["player_id", "name", "age", "position", "club", "season", "minutes_played"]

# Only players with a season in the most recent RECENT_SEASONS seasons count as active.
# Excludes retired players, whom Transfermarkt still lists under their last club.
RECENT_SEASONS = 2

CURRENCY = "EUR"

# Transfermarkt sub_position labels. Agree this list with Developers 1 and 4.
POSITIONS = [
    "Goalkeeper",
    "Centre-Back",
    "Left-Back",
    "Right-Back",
    "Defensive Midfield",
    "Central Midfield",
    "Attacking Midfield",
    "Left Winger",
    "Right Winger",
    "Centre-Forward",
    "Second Striker",
]

# Suitability score weights: S = 0.35P + 0.30T + 0.20V + 0.15A. Must sum to 1.
WEIGHTS = {
    "performance": 0.35,
    "tactical_fit": 0.30,
    "value_for_money": 0.20,
    "age_potential": 0.15,
}

DEFAULT_TOP_N = 10

# Stats that preferred_attributes may name. Anything else is ignored and reported back.
PERFORMANCE_STATS = ["goals", "assists"]

# Per-90 rates treat anyone below this many minutes as if they had played it,
# so a single cameo goal can't produce an inflated rate.
MIN_MINUTES_FOR_RATE = 900

# Age/potential score: 100 at or below the first age, falling linearly to 0 at the second.
AGE_FULL_SCORE = 21
AGE_ZERO_SCORE = 33

# Explanations: a part scoring at or above STRENGTH_AT is a strength, at or below WEAKNESS_AT a weakness.
STRENGTH_AT = 70
WEAKNESS_AT = 30

# Club analysis: how many players each position needs before depth counts as thin.
SQUAD_DEPTH_NEEDED = {
    "Goalkeeper": 2,
    "Centre-Back": 3,
    "Left-Back": 1,
    "Right-Back": 1,
    "Defensive Midfield": 2,
    "Central Midfield": 2,
    "Attacking Midfield": 1,
    "Left Winger": 1,
    "Right Winger": 1,
    "Centre-Forward": 2,
    "Second Striker": 0,
}
AGEING_AVERAGE_AGE = 30  # a position averaging this age or older is flagged
OUTPUT_NOT_JUDGED = ["Goalkeeper", "Centre-Back"]  # goals + assists say little here
