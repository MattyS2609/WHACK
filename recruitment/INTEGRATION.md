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
| `forecast_player_value()`, `recommend_destinations()` | Built and tested on real data (`data/cleaned_players.csv`, `data/processed/clubs.csv`) |
| `analyse_custom_profile()` | Built and tested; for `POST /custom-player/analyse` |
| Backtests R1 (forecasts) and R2 (recommendations) | Built and tested; in `research/reports/latest.json` via `record_external_result`; raw results in `recruitment/reports/backtests.json` |
| API endpoints (`backend/routes/recruitment.py`) | Built and tested |
| Speed on real data | `POST /recommendations` about 0.4s; destinations about 2s; custom profile about 2s; both backtests about 30s (offline) |
| Valuation model | Falls back to market value until `valuation/saved_model.joblib` is trained |

## Public interface

```python
from recruitment import recommend_players, analyse_club, forecast_player_value, recommend_destinations, analyse_custom_profile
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

### `forecast_player_value(player_id, horizons=(1, 2, 3), players=None) -> dict`

```json
{
  "player_id": 592979,
  "current_value": 5000000,
  "currency": "EUR",
  "status": "ok",
  "forecasts": [
    {"seasons_ahead": 1, "median": 4200000, "low": 2500000, "high": 8600000},
    {"seasons_ahead": 2, "median": 4500000, "low": 1500000, "high": 10600000}
  ],
  "comparables": 40,
  "confidence": "high",
  "evidence": ["40 similar Attacking Midfields aged 24-26 valued around 5000000; realised changes are used for each horizon"]
}
```

- `current_value` is today's `market_value_in_eur`, the same value `/players/{id}` shows. Comparables use end-of-season values.
- Comparables are up to 40 same-position player-seasons closest on age, value, value change, output per 90 and output change. `low` and `high` are their 10th and 90th percentile outcomes.
- **Leak-free:** a comparable counts only when its outcome was observed by the player's latest season.
- A horizon with no comparables is **left out** of `forecasts`, with a line in `evidence`. `forecasts` can therefore be shorter than `horizons`, or empty.
- `status: "insufficient_data"`, with `forecasts: []`, means the player has no season in the last 2 seasons (`config.RECENT_SEASONS`). `evidence[0]` says why.
- `confidence` is `high` with 20+ comparables, `medium` with 5+, otherwise `low`.
- Raises `ValueError("Unknown player ...")`: map it to 404.
- For many forecasts on one table, build `Forecaster(players)` once and call `.forecast(player_id)`.

### `recommend_destinations(player_id, window=0, players=None, clubs=None) -> dict`

```json
{
  "player_id": 592979, "window": 0, "currency": "EUR", "status": "ok",
  "destinations": [
    {"club": "Galatasaray", "compatibility_score": 91,
     "score_breakdown": {"affordability": 100, "positional_need": 100, "profile_fit": 100, "development_fit": 38},
     "reasons": ["Estimated budget EUR 43,716,667 versus EUR 5,000,000 player value",
                 "high need for Attacking Midfield (No players)",
                 "Recruitment median age is 25; player age is 25"]}
  ]
}
```

- Compatibility = 0.35 affordability + 0.30 positional need + 0.20 profile fit + 0.15 development fit.
- Only clubs active in the last 2 seasons of `clubs.csv` are ranked, one per `club_id`. The player's own club is excluded.
- `window` 1 or 2 uses the forecast median for that many seasons ahead as the player value.
- `status: "insufficient_data"` (with `reason` and `destinations: []`) means the player has no recent season, or there is no forecast for that window.
- Budgets are **estimated** from past transfer spending (Developer 1). Always label them that way.
- `ValueError` means either an unknown player (map to 404) or an invalid window (map to 422).

### `analyse_custom_profile(profile, players=None, clubs=None) -> dict`

For `POST /custom-player/analyse`. Input:
- Required: `position` (a `config.POSITIONS` label), `age`, and `market_value` (EUR). Pass Developer 2's predicted value; this function never estimates value itself.
- Optional: `minutes_played`, `goals`, `assists` and `club`.

```json
{
  "forecast": {"player_id": "custom", "current_value": 8000000, "status": "ok", "forecasts": [...],
               "comparables": 40, "confidence": "high", "evidence": [...]},
  "destinations": [
    {"window": 0, "currency": "EUR", "status": "ok", "destinations": [...]},
    {"window": 1, "currency": "EUR", "status": "ok", "destinations": [...]},
    {"window": 2, "currency": "EUR", "status": "insufficient_data", "reason": "No forecast 2 seasons ahead", "destinations": []}
  ]
}
```

- Each `destinations` item has the same shape as `recommend_destinations()`.
- Missing stats count as zero output, and the evidence lists them.
- Raises `ValueError` for an unknown position, an age outside 0–100, or a missing or negative value. Map it to 422.

### Backtests: `backtest_forecasts()`, `backtest_recommendations()` (for Developer 2)

`python -m recruitment.backtest` replays the seasons 2020/21–2023/24 and writes both results to `recruitment/reports/backtests.json`. It then adds them to the research report with `research.run.record_external_result`, which re-applies Holm across every hypothesis. It takes about 30 seconds, and needs an existing report (`python -m research.run`).

`external_result(result)` converts a result to the exact fields Developer 2's `record_external_result` accepts.

| ID | Question | Real-data verdict (in the research report) |
| --- | --- | --- |
| R1-forecast | Do similar-player forecasts predict next season's value better than "value unchanged"? | **Real**: €342k lower error per prediction (CI €304k to €381k), 4/4 seasons |
| R2-recommendations | Do recommended players (top 5 per position by suitability score) gain more value than same-position peers priced within ±25%? | **Lucky**: €178k more on average, but the CI (−€1.39m to €1.80m) crosses zero and it won 2/4 seasons; adjusted p = 1.00 across 16 hypotheses |

Each result is a **raw research result**, the shape `research.hypotheses.finalize()` Holm-adjusts and judges:
- Main fields: `id`, `question`, `baseline_label`, `challenger_label`, `improvement_eur`, `ci_95`, `p_value`.
- Season fields: `seasons_won`, `seasons_won_count`, `test_seasons_count`, `per_season`.
- Counts: `rows`, `players`.
- The interval and p-value come from `research.statistics` (a player-clustered bootstrap and a paired permutation test).
- The included `verdict` treats this as the only test. Adding a result to the report must re-run `finalize` over every hypothesis.
- The test `recruitment/tests/test_backtest.py::test_backtests_produce_results_the_research_engine_can_judge` checks this contract.

Season values come from `historical_market_value_in_eur` (the valuation at season end), never from today's `market_value_in_eur`. Backtests build `Forecaster(..., from_todays_value=False)`, so a past season's forecast starts from that season's own value.

`RECRUITMENT_CLUBS_CSV` can point at a different club table. If `data/processed/clubs.csv` is missing, destinations use an explicit mock club table built from the sample data.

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
| `GET /clubs` | Sorted names of clubs in the project's six leagues (`list_clubs()`) | n/a |
| `GET /clubs/{club}/needs` | `analyse_club()` output. `{club}` is the club **name**, URL-encoded (`Northbridge%20FC`) | 404 `{"detail": "Unknown club ..."}` |
| `POST /recommendations` | `recommend_players()` output; JSON body as in the input table above | 422: FastAPI validation errors (`detail` is a list) for missing/invalid fields or `budget <= 0`; engine errors (`detail` is a string) for an unknown position or invalid weights |
| `GET /players/{player_id}/forecast` | `forecast_player_value()` output | 404 for an unknown player; `status: "insufficient_data"` (200) without a recent season |
| `GET /players/{player_id}/destinations?window=0` | `recommend_destinations()` output; `window` is 0, 1 or 2 | 404 for an unknown player; 422 for an invalid window |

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

## League scope

Club recruitment covers the project's six leagues (ADR 0002): `config.LEAGUES` (GB1, ES1, IT1, L1, FR1, NL1), taken from `data.contracts.DOMESTIC_LEAGUES`. A club's league is its latest season's league in `data/processed/clubs.csv`.
- `list_clubs()` only lists in-scope clubs.
- `recommend_players()` only shortlists players whose current club is in scope (matched by `current_club_id`, or by name).
- `recommend_destinations()` only ranks in-scope clubs.

Rules live in `recruitment/scope.py`. If the club table has no league column, or describes none of the players' clubs, nothing is filtered.

## Known limitations

- Transfermarkt has no passing, defensive or tactical stats. "Tactical fit" = minutes played; "performance" = goals + assists per 90 (players under 900 minutes are treated as 900).
- Performance favours attacking output, so it says little about goalkeepers and centre-backs.
- League strength isn't accounted for: 0.5 per 90 in the Championship counts the same as in the Premier League.
- Until a trained valuation model exists, prices fall back to current market values.
- Forecasts use similar players' past value changes, not club, league or contract context. Horizons beyond the data's last season are left out, not guessed.
- R2 tests the suitability ranking without a club's needs or budget. It shows whether the scoring picks players whose value rises, not whether the picks suit a particular club.
- `players.py` still defines its own `/players/{id}/forecast` and `/destinations`. They never run, because this router is mounted first. Developer 4 should remove them.
