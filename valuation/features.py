"""Historical feature definitions shared by preparation, training and serving."""

# Base four inputs remain required; historical context is optional for older callers.
OPTIONAL_NUMERIC_FEATURES = (
    "previous_market_value_in_eur", "previous_valuation_age_days",
    "previous_season_minutes_played", "previous_season_goals", "previous_season_assists",
    "minutes_change", "goals_change", "assists_change",
)
CATEGORICAL_FEATURES = ("historical_domestic_competition_id",)
SIGNED_FEATURES = ("minutes_change", "goals_change", "assists_change")
OPTIONAL_INPUTS = OPTIONAL_NUMERIC_FEATURES + CATEGORICAL_FEATURES + (
    "previous_valuation_date", "feature_cutoff_date",
)
# This is competition identity, not a manually invented league-difficulty rating.
DOMESTIC_COMPETITIONS = {"L1", "ES1", "GB1", "FR1", "NL1", "PO1"}
