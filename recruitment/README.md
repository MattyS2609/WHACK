# Recruitment engine (Developer 3)

Analyses a club's squad, finds positional needs, and recommends a ranked shortlist of players to sign.

## Setup and tests

From the repository root:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r recruitment/requirements.txt
python -m pytest recruitment
```

Until `data/cleaned_players.csv` has data, the engine uses the made-up players in
`tests/fixtures/sample_players.csv`. Until `valuation/prediction.py` exposes
`predict_player_value()`, it uses each player's current market value as the prediction.

## Interface

| Function | Used by | Purpose |
| --- | --- | --- |
| `recommend_players(requirements)` | `POST /recommendations` | Ranked shortlist with scores and explanations |
| `analyse_club(club)` | `GET /clubs/{id}/needs` | Squad breakdown and positional needs |
| `list_clubs()` | `GET /clubs` | Clubs available to select |

Input and output shapes are documented at the top of `recruitment_engine.py` and `club_analysis.py`.

## Scoring

`S = 0.35 × performance + 0.30 × tactical fit + 0.20 × value for money + 0.15 × age/potential`

Each component is 0–100 relative to the other candidates. Weights live in `config.py`.

## Files

| File | Role |
| --- | --- |
| `config.py` | Column names, position list, weights. Update when Developer 1's schema lands. |
| `data.py` | Loads the player dataset |
| `valuation.py` | Wraps Developer 2's `predict_player_value()` |
| `recruitment_engine.py` | Filtering, ranking, output shape |
| `scoring.py` | Suitability score and explanations |
| `club_analysis.py` | Squad breakdown and needs |

## Open questions for the team

- **Schema:** column names in `config.py` are provisional until Developer 1 publishes theirs.
- **Positions:** using Transfermarkt sub-positions (e.g. "Defensive Midfield"). Developer 4's form must use the same list.
- **Currency:** all values in EUR.
- **Budget:** compared against the *predicted* value, not the current Transfermarkt value.
- **Stats available:** Transfermarkt has goals, assists and minutes, not passing or interceptions, so tactical fit uses simpler measures.
