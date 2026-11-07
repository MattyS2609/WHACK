# Shared data contract and cleaning rules

The source is [dcaribou/transfermarkt-datasets](https://github.com/dcaribou/transfermarkt-datasets).
`data/contracts.py` defines shared feature names and recruitment column mappings.
Run from the repository root:

```sh
python -m data.data_pipeline --download
python -m valuation.train_model
```

Omit `--download` to reuse local raw tables. The build reads `players`, `games`,
`appearances` and `player_valuations` as CSV or gzip CSV. The download command also
extracts the other upstream tables for completeness. Transfer fees are not used.

## Outputs and their consumers

| Output | Consumer / purpose |
| --- | --- |
| `data/cleaned_players.csv` | Recruitment catalogue: eligible player-season rows |
| `data/processed/valuation_training.csv` | Default valuation training input; historical features and later labels |
| `data/processed/player_season.csv` | All aggregated player-seasons before eligibility filtering |
| `data/processed/filtered_appearances.csv` | Deduplicated appearances in allowed competitions and stages |
| `data/processed/filtered_games.csv` | Games represented by those appearances |
| `data/processed/pipeline_report.json` | Applied filters, output counts and missing-value counts |

Override locations using `--raw-dir`, `--output` and `--processed-dir`. When using
custom output locations, pass the generated training CSV via `--data` to training.
Outputs are overwritten on rerun. Do not train directly on `cleaned_players.csv`:
its historical valuation can predate the end of the feature window.

## Cleaning and selection

1. IDs are positive integers; unusable IDs become null and are excluded from joins.
   Player profiles retain the first row per ID. Exact appearance/game duplicates
   are removed; conflicting player/game or game-ID rows raise an error.
2. Retain competitions `L1`, `ES1`, `GB1`, `FR1`, `NL1`, `PO1`, `CL`, `EL`, `USC`,
   `FIWC`, `EURO`. This is the project's chosen subset, not all upstream coverage.
3. For `FIWC` and `EURO`, retain quarter-finals, semi-finals and finals only.
   Round-of-16 (`1/8-finals`), group and third-place matches are excluded.
4. Seasons run July 1 through June 30. Invalid appearance dates are excluded from
   season aggregation. Each appearance counts once after deduplication.
5. Numeric statistics are converted to numbers. Missing, invalid, negative or
   infinite statistics remain unknown. A season total is null if any contributing
   observation is unknown; missing card columns also remain null. Zero means an
   observed zero, not a missing statistic.
6. Recruitment eligibility requires at least 20 filtered appearances across the
   snapshot (`--minimum-appearances` overrides this). Historical training eligibility
   instead requires this many appearances **by that row's feature cutoff**, so later
   matches cannot qualify an earlier training example.
7. Values must be finite and non-negative. Invalid dated valuation rows are excluded;
   exact duplicates are removed and conflicting player/date values fail the build.
8. Goals/assists per 90 use the season total divided by minutes, multiplied by 90.
   Unknown or zero minutes produce null rates. Progressive passing is always null;
   unavailable advanced metrics are never invented.

## Canonical attributes

| Column | Meaning and use |
| --- | --- |
| `player_id`, `name` | Stable identity and display name; neither trains the model |
| `season`, `season_start_year` | Season label and starting year |
| `age_at_season_start` | Whole years of age on July 1; used by training and recruitment |
| `minutes_played`, `goals`, `assists` | Season totals in filtered competitions; model features |
| `position`, `sub_position` | Current broad/specific profile labels; recruitment filters by `sub_position` |
| `current_club_id`, `current_club_name` | Current snapshot club, not a historical club assignment |
| `date_of_birth`, `height_in_cm`, `foot`, `country_of_citizenship` | Retained profile fields |
| `yellow_cards`, `red_cards` | Nullable season totals; not model features |
| `goals_per_90`, `assists_per_90`, `progressive_passes_per_90` | Derived or explicitly unavailable metrics |
| `season_appearances` | Filtered appearance count in this season |
| `total_filtered_appearances` | Player's count across the whole snapshot |
| `appearances_at_cutoff` | Cumulative count through this season |
| `feature_cutoff_date` | June 30 at the end of the feature season |

## Valuation meanings must remain separate

| Column | Meaning |
| --- | --- |
| `market_value_in_eur` | Current profile value; recruitment fallback and price reference |
| `highest_market_value_in_eur` | Profile's lifetime maximum; never a model input |
| `historical_market_value_in_eur` | Most recent value on/before season end; diagnostic only |
| `historical_valuation_date` | Actual date of that diagnostic valuation |
| `next_market_value_in_eur` | Training target: first value strictly after season end, within 365 days |
| `valuation_date` | Actual observation date of the training target |
| `currency` | `EUR` in the training export |

The training export contains `player_id`, `season`, the four numeric model features,
`feature_cutoff_date`, `valuation_date`, `next_market_value_in_eur` and `currency`.
Rows without a subsequent value within 365 days are omitted, not assigned fabricated
labels. The latest feature snapshot is retained if a player/target-date would repeat.
Current club, position, league, current value and maximum value are excluded from
training because their historical availability is not established.

## Limits to interpretation

The upstream README reports a snapshot current to 6 July 2026 with updates paused;
valuation records stop on 12 June 2026. Download availability does not imply current
player data. Recent seasons may have no future labels and will not enter training.
Check the upstream status and the generated reports before presenting results.

Recruitment uses snapshot clubs and the latest season within two seasons of the
newest year in the file. Its displayed `age` means age at that season's start,
not today's age. Partial recent-season totals are possible; training uses complete
calendar-season windows but cannot establish complete source coverage. Outputs
estimate a subsequent recorded market value, not a transfer fee or guaranteed live
price. The four-feature baseline does not account for position or league strength.
