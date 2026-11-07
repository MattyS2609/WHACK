# Clean player dataset schema

cleaned_players.csv contains one row per player_id and season. It is produced
by data_pipeline.py from the public Transfermarkt dataset exports.

| Column | Meaning |
| --- | --- |
| player_id | Stable Transfermarkt player identifier; the join key. |
| season, season_start_year | Season label and its starting year. |
| name, position, sub_position, foot | Player profile fields. |
| current_club_id, current_club_name | Club fields from the player table. |
| date_of_birth, age_at_season_start, height_in_cm | Player demographics. |
| minutes_played, goals, assists | Season totals from appearances. |
| goals_per_90, assists_per_90 | Totals divided by minutes and multiplied by 90; null when minutes are zero. |
| progressive_passes_per_90 | Always null: this source does not provide progressive-pass data. |
| historical_market_value_in_eur | Latest valuation on or before the season end. |
| market_value_in_eur | Current profile value supplied by the player table. |
| highest_market_value_in_eur | Player's historical maximum value as supplied by Transfermarkt. |

The source transfers table is downloaded to data/raw for completeness, but
transfer fees are not merged into this output: a transfer fee is an observed
transaction amount, not a market valuation. No player statistics are inferred
when the source is missing them.

## Limitations

- The upstream repository is a historical snapshot that may not be refreshed.
- A valuation is only available when a player has a valuation record on or
  before the end of that season.
- Appearance data covers the competitions represented by the upstream source,
  not every competition in world football.
- The dataset contains no progressive passes, xG, xA, or other advanced metrics.
