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
| Real data and real valuation model | Not connected; falls back to sample data and market value (see below) |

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
      "stats": {"league": "Championship", "minutes_played": 2900, "goals": 3, "assists": 2},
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
- `stats` holds the raw season figures behind the scores.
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

## Developer 1: data

`recruitment/` reads `data/cleaned_players.csv`. While that file is missing or empty it uses `recruitment/tests/fixtures/sample_players.csv` and prints a warning.

Columns it needs (current assumed names; Developer 3 changes only `recruitment/config.py` `COLUMNS` to match yours):

| Assumed name | Meaning |
| --- | --- |
| `player_id` | Stable integer ID, unique per player |
| `name` | Display name |
| `age` | Age at that row's date |
| `position` | **Specific** position, Transfermarkt `sub_position` (e.g. `Defensive Midfield`, `Centre-Back`) |
| `club` | Club name, consistent spelling across rows |
| `league` | League name |
| `season` | Time key used to pick each player's latest row (a season or a date both work) |
| `minutes_played`, `goals`, `assists` | Numeric totals for that row |
| `market_value` | Transfermarkt valuation in EUR (not a transfer fee) |

Needs from you:
- **Both position columns.** Recruitment needs the specific `sub_position`; Developer 2's model example uses the broad position (`Midfielder`). Please provide both, and confirm the exact labels so `config.POSITIONS` and Developer 4's form match.
- **Your final column names and time column** (Developer 2 assumes `valuation_date`).
- Multiple rows per player are fine; recruitment uses the latest one.

## Developer 2: valuation

Recruitment calls `valuation.prediction.predict_player_value(player)` once per candidate, after filtering by position, age and club, passing the **whole CSV row** as a dict. It reads only `result["predicted_value"]`.

- Required keys your model uses (`age`, `minutes_played`, `goals`, `assists`, `position`, `league`, `club`) are present in each row under the same names.
- If the function raises `FileNotFoundError` (no trained model), recruitment falls back to `market_value` with a warning. Any other exception is passed on.
- Please keep the function name and the `predicted_value` return key stable.
- **Position mismatch:** rows carry the specific position in `position`. If your model is trained on the broad position, agree a column name with Developer 1 (e.g. keep `position` broad and add `sub_position`), and tell Developer 3.
- Performance: with real data a request may value hundreds of candidates one at a time. If that's slow, a batch function (DataFrame in, values out) would help.

## Developer 4 and backend: API and frontend

Suggested endpoint mapping:

| Endpoint | Call |
| --- | --- |
| `POST /recommendations` | `recommend_players(body)` → return as-is; `ValueError` → 422 with the message |
| `GET /clubs` | `list_clubs()` |
| `GET /clubs/{id}/needs` | `analyse_club(name)`; `ValueError` → 404. Recruitment identifies clubs by **name**, not ID. |
| `GET /positions` (optional) | `config.POSITIONS`, to populate the form's position dropdown |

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
