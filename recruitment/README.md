# Recruitment engine (Developer 3)

Analyses a club's squad, finds positional needs, and recommends a ranked shortlist of players to sign.

## Setup and tests

From the repository root:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r recruitment/requirements.txt -r backend/requirements.txt
python -m pytest recruitment backend
python -m recruitment.backtest       # R1/R2 backtests, added to research/reports/latest.json
uvicorn backend.main:app --reload    # API at http://localhost:8000/docs
```

If `data/cleaned_players.csv` is missing, the engine uses the made-up players in
`tests/fixtures/sample_players.csv`. Until a trained model exists, it uses each player's current market value as a fallback, with a warning.

## Interface

| Function | Used by | Purpose |
| --- | --- | --- |
| `recommend_players(requirements)` | `POST /recommendations` | Ranked shortlist with scores and explanations |
| `analyse_club(club)` | `GET /clubs/{club}/needs` | Squad breakdown and positional needs |
| `list_clubs()` | `GET /clubs` | Clubs available to select |
| `forecast_player_value(player_id)` | `GET /players/{id}/forecast` | Value 1–3 seasons ahead from similar players, with a range |
| `recommend_destinations(player_id, window)` | `GET /players/{id}/destinations` | Clubs ranked by compatibility now and in the next two windows |
| `analyse_custom_profile(profile)` | `POST /custom-player/analyse` | Forecast and destinations for a player not in the data |

Input and output shapes are in `INTEGRATION.md`.

## Backtests

`python -m recruitment.backtest` (about 30 seconds) writes `reports/backtests.json` and adds both results to the research report:
- **R1, forecasts vs value unchanged: real.**
- **R2, recommended players vs price peers: lucky** (better on average, but the interval crosses zero).

## Scoring

`S = 0.35 × performance + 0.30 × tactical fit + 0.20 × value for money + 0.15 × age/potential`

Each part is a 0–100 percentile against **every player in the requested position**, so a score
doesn't change depending on who else made the shortlist:

| Part | Measured by |
| --- | --- |
| Performance | Goals + assists per 90 (or only the stats in `preferred_attributes`). Players under 900 minutes are treated as 900. |
| Tactical fit | Minutes played, as evidence of being a regular starter. No tactical data exists in Transfermarkt. |
| Value for money | `50 + (quality − price) / 2`, where quality is the average of the two above and price is the predicted value's percentile among market values in the position. |
| Age / potential | Fixed scale: 100 at 21 or under, falling to 0 at 33. |

Weights live in `config.py` and can be overridden per request with `"weights"`. The response
includes the weights used and any `preferred_attributes` the data can't measure (`ignored_attributes`).

## Files

| File | Role |
| --- | --- |
| `config.py` | Position list and weights; column names are shared through `data/contracts.py`. |
| `data.py` | Loads the player dataset |
| `valuation.py` | Wraps Developer 2's `predict_player_value()` |
| `recruitment_engine.py` | Filtering, ranking, output shape |
| `scoring.py` | Suitability score and explanations |
| `club_analysis.py` | Squad breakdown and needs |
| `forecasting.py` | Leak-free historical value forecasts with uncertainty |
| `destinations.py` | Club destination compatibility rankings |
| `custom_profile.py` | Forecast and destinations for a custom player |
| `backtest.py` | R1 and R2 backtests in the research engine's result shape |

## Open questions for the team

- **Schema:** `data/contracts.py` and `data/SCHEMA.md` define the aligned contract, including the project's six leagues (`DOMESTIC_LEAGUES`). Recruitment uses league only to decide scope; the valuation model uses the historical domestic league as a feature.
- **Positions:** using Transfermarkt sub-positions (e.g. "Defensive Midfield"). Developer 4's form must use the same list.
- **Currency:** all values in EUR.
- **Budget:** compared against the *predicted* value, not the current Transfermarkt value.
- **Stats available:** Transfermarkt has goals, assists and minutes, not passing or interceptions, so tactical fit uses simpler measures.

Missing goals/assists stay null in response statistics; incomplete performance data
receives a neutral score and an explicit weakness note. Age refers to season-start
age, and current club refers to the source snapshot. These are not live facts.
