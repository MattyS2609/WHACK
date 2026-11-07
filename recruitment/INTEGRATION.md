# Recruitment engine: integration notes

For developers (and their coding agents) whose work connects to `recruitment/`. Owner: Developer 3, branch `recruitment`.

**Rules for agents working outside `recruitment/`:**
- Don't edit files in `recruitment/`. If you need a change there, describe it to Developer 3.
- Import only the public functions listed below; everything else is internal and may change.
- Run from the repository root so `recruitment` and `valuation` import as packages.
- Check `python -m pytest recruitment` still passes after integrating (needs `pandas`, `pytest`).

## Status

| Piece | Status |
| --- | --- |
| `recommend_players()`: filtering, scoring, ranking | Built and tested |
| `strengths` / `weaknesses` and raw `stats` in each recommendation | Built and tested |
| `analyse_club()`, `list_clubs()` | Built and tested |
| `forecast_player_value()`, `recommend_destinations()` | Built and tested; use mock fallbacks until Developer 1's tables arrive |
| Forecast/recommendation backtests | Built and tested; returns Developer 2 hypothesis result shape |
| API endpoints (`backend/routes/recruitment.py`) | Built and tested |
| Real data and real valuation model | Mapped to Developer 1's schema; not yet run on real data (no rows yet). Falls back to sample data and market value until both exist |

## Public interface

```python
from recruitment import recommend_players, analyse_club
from recruitment.club_analysis import list_clubs
from recruitment import config  # config.POSITIONS, config.WEIGHTS, config.PERFORMANCE_STATS, config.CURRENCY
```

### `recommend_players(requirements, players=None, top_n=10) -> dict`

Input:

| Field | Required | Type | Notes |
| --- | --- | --- | --- |
| `club` | Yes | str | Requesting club's name, exactly as in the dataset. Its own players are excluded. |
| `position` | Yes | str | Must be one of `config.POSITIONS`, e.g. `"Defensive Midfield"` (not "Defensive Midfielder"). |
| `budget` | Yes | number | EUR. Compared against each player's **predicted** value. |
| `max_age` | No | int | Inclusive. Omit for no limit. |
| `preferred_attributes` | No | list[str] | Only `config.PERFORMANCE_STATS` (`goals`, `assists`) are used; others come back in `ignored_attributes`. |
| `weights` | No | dict | Any subset of `performance`, `tactical_fit`, `value_for_money`, `age_potential`. Merged with defaults, rescaled to sum to 1. |

Output (all values are plain JSON-safe types):

```json
{
  "club": "Northbridge FC",
  "position": "Defensive Midfield",
  "currency": "EUR",
  "weights": {"performance": 0.35, "tactical_fit": 0.30, "value_for_money": 0.20, "age_potential": 0.15},
  "ignored_attributes": [],
  "recommendations": [
    {
      "player_id": 19,
      "player_name": "Sam Template",
      "age": 23,
      "position": "Defensive Midfield",
      "club": "Eastgate Athletic",
      "predicted_value": 5000000,
      "suitability_score": 69,
      "score_breakdown": {"performance": 50, "tactical_fit": 90, "value_for_money": 60, "age_potential": 83},
      "stats": {"minutes_played": 2900, "goals": 3, "assists": 2},
      "strengths": [
        "Regular starter: 2,900 minutes played, more than 90% of players at Defensive Midfield",
        "Young with room to develop: age 23"
      ],
      "weaknesses": []
    }
  ]
}
```

- `recommendations` is sorted by `suitability_score` (int, 0–100) descending; ties go to the cheaper player. It may be empty.
- `score_breakdown` values are ints 0–100: percentiles against every player in that position, except `age_potential` (100 at age ≤21, falling to 0 at 33).
- `strengths` / `weaknesses` are plain-English lines, strongest first. A part scoring ≥70 is a strength, ≤30 a weakness, each stating the real figure behind it. Players under 900 minutes also get a "Small sample" weakness. Either list may be empty.
- `stats` holds raw season figures; unknown goals/assists are JSON null, never invented zeros.
- Raises `ValueError` with a readable message for a missing required field, unknown position, or invalid weights. Map it to HTTP 422.

### `analyse_club(club, players=None) -> dict`

```json
{
  "club": "Northbridge FC",
  "positions": [
    {"position": "Defensive Midfield", "players": 1, "names": ["Eli Stub"], "average_age": 33.0,
     "need_level": "high",
     "reasons": ["Only 1 player (2 needed)", "Average age 33.0",
                 "Low output: 0.06 goals + assists per 90, better than only 30% of players at Defensive Midfield"]},
    {"position": "Left-Back", "players": 0, "names": [], "average_age": null,
     "need_level": "high", "reasons": ["No players"]}
  ],
  "needs": ["Defensive Midfield", "Left-Back"]
}
```

- `positions` has one entry per `config.POSITIONS`, in that order. `average_age` is `null` when there are no players.
- Each position is judged on depth (fewer than `config.SQUAD_DEPTH_NEEDED`), age (average ≥30) and output (goals + assists per 90 in the bottom 30% for that position; not judged for goalkeepers and centre-backs).
- `need_level`: `"high"` (no players, or 2+ problems), `"medium"` (1 problem) or `"none"`. `needs` lists positions that aren't `"none"`, most urgent first. A natural UI: pre-fill the recruitment form's position with `needs[0]`.
- `club` is the club **name**. Raises `ValueError` if no players belong to it; map to HTTP 404.

### `list_clubs(players=None) -> list[str]`

Sorted club names from each player's latest season, for the club selector.

### `forecast_player_value(player_id, horizons=(1, 2, 3)) -> dict`

Returns current value, median/10th/90th percentile future values, comparable count,
confidence (`low`, `medium`, or `high`) and evidence. Comparables are same-position
player-seasons matched on age, value, value change and performance change; a future
value is joined only when it is strictly after that historical season cutoff.
Thin history produces wider intervals and reduced confidence.

### `recommend_destinations(player_id, window=0) -> dict`

Ranks clubs using estimated budget affordability, the positional need from
`analyse_club()`, recruitment median-age fit and development fit. `window` 1 or 2
uses the corresponding forecast median as the estimated player value. Every result
includes the numeric score components and plain-English reasons.

`RECRUITMENT_CLUBS_CSV` and `RECRUITMENT_VALUATION_HISTORY_CSV` can point at
Developer 1's delivered tables. Until then, the destination module creates an
explicit in-memory mock club table from the sample data.

## Developer 1: data

`recruitment/` reads `data/cleaned_players.csv`. While that file is missing or empty it uses `recruitment/tests/fixtures/sample_players.csv` (same columns as yours) and prints a warning.

Recruitment is built against your `data/SCHEMA.md` (data-pipeline branch). Columns it uses:

| Your column | Used for |
| --- | --- |
| `player_id`, `name` | Identity and display |
| `sub_position` | Position matching; labels must match `config.POSITIONS` (e.g. `Defensive Midfield`) |
| `position` | Broad profile position, not a valuation feature |
| `current_club_name` | Club; also excludes a club's own players from its shortlist |
| `age_at_season_start` | Age filter and age score |
| `season_start_year` | Picks each player's latest season and which players are active |
| `minutes_played`, `goals`, `assists` | Scoring and stats |
| `market_value_in_eur` | Price until Developer 2's model is trained; price reference for value for money |

Behaviour:
- Rows missing `player_id`, `name`, `age_at_season_start`, `sub_position`, `current_club_name`, `season_start_year` or `minutes_played` are skipped.
- Only each player's latest season is used, and only players whose latest season is within the 2 most recent seasons in the file (`config.RECENT_SEASONS`), so retired players listed under old clubs are left out.
- Shared field names are defined in `data/contracts.py`; update consumers and contract tests together. Missing goals/assists remain null in responses and receive a neutral performance score with an explanation.

## Developer 2: valuation

Recruitment calls `valuation.prediction.predict_player_value(inputs)` after position,
age and club filtering. `model_input()` passes exactly `age_at_season_start`,
`minutes_played`, `goals`, `assists`, using shared names in `data/contracts.py`.
Missing values become `None`; current club, position and league are not model inputs.

Training reads `data/processed/valuation_training.csv`; recruitment reads
`data/cleaned_players.csv`. The training target is the next recorded value strictly
after the season cutoff, within 365 days. The returned `predicted_value` is an
estimate with that horizon, not a live price or transfer fee. See `data/SCHEMA.md`.

No model: `FileNotFoundError` triggers a warning and fallback to current
`market_value_in_eur`. Other exceptions propagate. Existing version-1 models must
be retrained to version 2. The public function name and response keys are unchanged.
League is unavailable in the current export; do not invent it for reports.

## Developer 4 and backend: API and frontend

The recruitment endpoints are built in `backend/routes/recruitment.py` and included in `backend/main.py`.

Run the API from the repository root:

```bash
source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload    # http://localhost:8000, interactive docs at /docs
python -m pytest backend             # API tests
```

| Endpoint | Returns | Errors |
| --- | --- | --- |
| `GET /positions` | `config.POSITIONS`, for the form's position dropdown | n/a |
| `GET /clubs` | Sorted club names (`list_clubs()`) | n/a |
| `GET /clubs/{club}/needs` | `analyse_club()` output. `{club}` is the club **name**, URL-encoded (`Northbridge%20FC`) | 404 `{"detail": "Unknown club ..."}` |
| `POST /recommendations` | `recommend_players()` output; JSON body as in the input table above | 422: FastAPI validation errors (`detail` is a list) for missing/invalid fields or `budget <= 0`; engine errors (`detail` is a string) for an unknown position or invalid weights |

- CORS allows `http://localhost:3000` by default. Set `FRONTEND_ORIGINS` (comma-separated) for other origins, e.g. a deployed frontend.
- The dataset is loaded on the first request and reused; restart the server after `data/cleaned_players.csv` changes.
- To add other endpoints (`/players`, `/scouting-report`), create a router in `backend/routes/` and add one `app.include_router(...)` line in `backend/main.py`. Please leave `backend/routes/recruitment.py` to Developer 3.

Frontend notes:
- Position dropdown must use the exact labels in `config.POSITIONS`.
- Money is EUR everywhere. Format for display only; send raw numbers.
- `score_breakdown` suits a four-bar chart; `weights` could drive sliders sent back as `weights`.
- Show `ignored_attributes` (e.g. "Interceptions aren't available in this dataset").
- `strengths`/`weaknesses` can be empty (an average player has neither); handle empty lists.
- Each recommendation includes raw `stats` (league, minutes, goals, assists) for the shortlist and scouting reports. Anything else (e.g. date of birth, nationality) comes from `GET /players/{id}`.
- For LLM scouting reports, use only fields from this response or the player record; `strengths`, `weaknesses` and `stats` are measured facts, so keep the LLM's opinions visibly separate. `tactical_fit` is measured from minutes played, not tactics; prompts should not describe it as tactical analysis.

## Known limitations

- Transfermarkt has no passing, defensive or tactical stats. "Tactical fit" = minutes played; "performance" = goals + assists per 90 (players under 900 minutes are treated as 900).
- Performance favours attacking output, so it says little about goalkeepers and centre-backs.
- League strength isn't accounted for: 0.5 per 90 in the Championship counts the same as in the Premier League.
- Until real data and a trained model exist, results come from 24 made-up players and current market values.
