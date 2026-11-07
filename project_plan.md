# Development plan: Football AI Researcher

Four-person plan for [`project_brief.md`](project_brief.md), starting about **hour 8** of 24 and building on what already exists. Each developer owns a complete part that can be built and tested alone, then integrated through the agreed interfaces below.

**Agree the interfaces in section 6 before coding.** They are what stops four working parts from not fitting together.

## 1. What the judges are asking for

> "Create an AI researcher that **tests its own ideas** and can **tell a real discovery from a lucky one**."

The brief covers testing ideas. It must also show **why a result is real and not luck**. Every research finding gets a verdict: **real**, **lucky** or **inconclusive**, backed by:

- **Paired confidence intervals:** resample players to get a 95% interval for "model A minus model B" error. A single average error is not enough.
- **Consistency across seasons:** a real improvement holds in most test seasons, not just one.
- **A chance baseline:** shuffle the target values to see how large an "improvement" luck alone produces.
- **Correction for many tests:** adjust p-values (Holm) because testing many hypotheses guarantees some lucky winners.
- **One untouched final test season:** never used to choose models or settings.

This runs through every workstream: Developer 2 applies it to models, Developer 3 to forecasts and recommendations, and Developer 4 presents it.

## 2. Decisions for the whole team (first 30 minutes)

| Issue | Recommendation |
| --- | --- |
| Brief says top five leagues; data has L1, ES1, GB1, FR1, NL1, PO1 (no Serie A) | Switch to `GB1, ES1, L1, IT1, FR1` to match the brief, or update the brief. Decide once. |
| Brief says "does not assume access to minutes played" | The data has minutes and every model uses them. Delete that sentence from the brief. |
| Club transfer budgets aren't published anywhere | Call them **estimated** budgets everywhere (UI, report), derived from past transfer spending. |
| Who merges into `main` | Matthew merges PRs. Everyone works on their own branch and opens a PR. |

## 3. Current state (hour 8)

| Developer | Done | Builds on it |
| --- | --- | --- |
| 1: Data | Pipeline downloads Transfermarkt, filters leagues, writes player-season CSV | Historical clubs, valuation history, club finances |
| 2: Valuation | XGBoost, Random Forest, previous-value baseline, chronological splits, error breakdowns. Baseline currently wins (MAE €1.67m) | Experiment runner and real-or-lucky statistics |
| 3: Recruitment | Club needs, ranked shortlist with explanations, API endpoints | Future values and transfer destinations |
| 4: Frontend | Dashboard UI on mock data | Real API, four dashboards, AI research assistant |

## 4. Work split

| | Developer 1 | Developer 2 | Developer 3 | Developer 4 |
| --- | --- | --- | --- | --- |
| **Owns** | Data and club context | Current valuation and research engine | Future values and transfer intelligence | Web app, API glue and AI assistant |
| **Brief sections** | 6, plus club inputs for 3 | 1, 5 | 2, 3, 4 | 7, plus LLM parts of 5 |
| **Folders** | `data/` | `valuation/`, `research/` | `recruitment/` | `frontend/`, `backend/routes/players.py`, `backend/routes/assistant.py` |
| **Estimated hours** | ~12 | ~13 | ~13 | ~13 |

Developer 1 has slightly less build work because everyone depends on their tables first; once delivered, they take on data checks, demo data and README upkeep.

---

## Part 1: Data and club context (Developer 1)

**Objective:** Every other part reads your tables. Deliver historical, leak-free data about players **and clubs**, early.

**Responsibilities**

1. Apply the team's league decision (section 2).
2. Add each player's **club and league at that season** (not just current club): `club_id`, `club_name`, `league` per player-season.
3. Export **valuation history**: every recorded valuation per player, for trajectory charts and forecasting.
4. Build a **clubs table** per club and season: squad market value, **estimated transfer budget** (e.g. from the past three seasons of transfer spending; document the method), and **recruitment profile** (median signing age and fee, positions signed).
5. Add **data-quality flags** per player (seasons available, valuations available), so other parts report reduced confidence instead of guessing.
6. Keep `data/SCHEMA.md` current and tell the team about any column change.

**Deliverables:** updated `data/data_pipeline.py`; `data/processed/valuation_history.csv`, `clubs.csv`, `transfers.csv`; club-at-season columns in `cleaned_players.csv`; `data/SCHEMA.md`; tests in `data/tests/`.

**Deadline:** clubs and valuation history by **hour 11**; Developers 2 and 3 use mocks until then.

### Prompt for Developer 1's coding agent

> You own the data layer of a football valuation research platform (24-hour hackathon, now at hour 8). Read `project_brief.md`, `project_plan.md` and `data/SCHEMA.md` first. Work only in `data/`.
>
> Extend `data/data_pipeline.py` so that, from the Transfermarkt tables it already downloads, it also produces:
> 1. Club and league **at the time of each season** for every player-season row (`club_id_at_season`, `club_name_at_season`, `league`), using the club the player made most appearances for that season.
> 2. `data/processed/valuation_history.csv`: `player_id, date, market_value_in_eur, club_id`.
> 3. `data/processed/clubs.csv`, one row per club and season: `club_id, club_name, league, season_start_year, squad_market_value_eur, estimated_budget_eur, budget_method, median_signing_age, median_signing_fee_eur, signings_count`. Estimate budget only from transfers dated **before** that season (no future information). Document the method in `budget_method`.
> 4. `data/processed/transfers.csv` cleaned (fees in EUR, dates, from/to club IDs). Keep fees separate from market valuations.
> 5. Per-player quality flags: `seasons_available`, `valuations_available`.
>
> Rules: never invent statistics; leave unknowns empty; use player and club IDs as keys, not names; nothing may use information dated after the row's cutoff. Apply the league list in `project_plan.md` section 2. Update `data/SCHEMA.md` with every new column and its meaning. Add tests in `data/tests/` for leakage and joins. The pipeline must still run with one command.

---

## Part 2: Current valuation and research engine (Developer 2)

**Objective:** Turn the existing model comparison into a **repeatable research engine** that tests hypotheses and gives each result a real / lucky / inconclusive verdict.

**Responsibilities**

1. Keep `predict_player_value()` stable for other parts (input and output unchanged).
2. Build an **experiment runner**: an experiment is a config (model, features, seasons, hyperparameters, position-specific or not); running it records the config and results to `research/experiments/`.
3. Turn the brief's five research questions into **hypothesis configs** `H1`–`H5`, plus the ones Developer 3 supplies for forecasts and recommendations.
4. Evaluate across **several test seasons** (walk-forward), keeping one final season untouched.
5. Compute the **real-or-lucky statistics** in section 1 for every hypothesis, with the verdict rule in section 6.3.
6. Error analysis: by position, value range, age and league; feature importance (permutation importance).
7. Write `research/reports/latest.json` (for the dashboard) and a readable `latest.md`.
8. Add `backend/routes/research.py` exposing the results.

**Deliverables:** `research/` package (runner, hypotheses, statistics, report), `backend/routes/research.py`, tests, README.

### Prompt for Developer 2's coding agent

> You own the current-valuation model and the research engine of a football valuation research platform (24-hour hackathon, now at hour 8). Read `project_brief.md`, `project_plan.md` (especially sections 1 and 6.3) and `valuation/README.md` first.
>
> Keep `valuation.prediction.predict_player_value()` and its output unchanged; other developers depend on it.
>
> Build a `research/` package that:
> 1. Defines experiments as configs (`model`, `features`, `train_seasons`, `test_seasons`, `hyperparameters`, `position_specific`) and runs them reproducibly (fixed seeds), saving config plus results to `research/experiments/<id>.json`.
> 2. Encodes the brief's five research questions as hypotheses H1–H5, each comparing a baseline config against a challenger config. Accept extra hypotheses in the same format (Developer 3 adds forecast and recommendation hypotheses; Developer 4's assistant proposes new ones).
> 3. Uses walk-forward evaluation over at least three test seasons, plus one final season never used for any choice.
> 4. For each hypothesis computes: MAE and RMSE for both sides; paired bootstrap 95% CI of the per-player error difference; how many test seasons the challenger won; a permutation test (shuffled targets) for chance; a Holm-adjusted p-value across all hypotheses tested; and a verdict using the rule in `project_plan.md` section 6.3.
> 5. Breaks errors down by position, value range, age band and league, and reports permutation feature importance.
> 6. Writes `research/reports/latest.json` (schema in `project_plan.md` section 6.3) and a readable `latest.md`.
> 7. Exposes `GET /research/hypotheses`, `GET /research/experiments`, `GET /research/report` and `POST /research/run` (runs one submitted hypothesis config, validated against the allowed models and features) in `backend/routes/research.py`.
>
> Rules: no information from after the prediction date; never select on the final test season; report losing results as clearly as winning ones; a hypothesis that fails the checks is "lucky" or "inconclusive", never "real". Prioritise a complete, honest run of H1–H5 over many experiments.

---

## Part 3: Future values and transfer intelligence (Developer 3)

**Objective:** Forecast each player's value 1–3 seasons ahead from similar players' histories, and use current and future values to match players with clubs, now and in later transfer windows.

**Responsibilities**

1. **Forecasting:** for a player, find historically similar players (position, age, value, recent value and performance trend) and use what happened to them to give median, low and high values 1, 2 and 3 seasons ahead, with the number of comparables and a confidence level.
2. **Backtest forecasts** against what actually happened, against a "value stays the same" baseline, and submit this as a hypothesis to Developer 2's engine.
3. **Destinations (player to clubs):** rank clubs by compatibility: affordability (estimated budget against value), positional need (existing club analysis), recruitment-profile fit (age and fee they usually sign) and development fit.
4. **Future windows:** the same ranking using forecast values for the next one or two windows, showing how a player's market changes.
5. **Club targets (club to players):** update the existing shortlist to score development potential from forecast growth instead of age alone.
6. **Real-or-lucky backtest of recommendations:** run the engine as of a past season and test whether recommended players' values rose more than randomly chosen players of the same position and price. Submit it as a hypothesis.
7. Routes in `backend/routes/recruitment.py`.

**Deliverables:** `recruitment/forecasting.py`, `recruitment/destinations.py`, `recruitment/backtest.py`, updated shortlist, routes, tests, `recruitment/INTEGRATION.md`.

### Prompt for Developer 3's coding agent

> You own forecasting and transfer intelligence for a football valuation research platform (24-hour hackathon, now at hour 8). Read `project_brief.md`, `project_plan.md` and `recruitment/INTEGRATION.md` first. Work in `recruitment/` and `backend/routes/recruitment.py`. Keep existing endpoints working.
>
> Build, test-first:
> 1. `forecast_player_value(player_id, horizons=(1, 2, 3))` in `recruitment/forecasting.py`: find the k most similar historical player-seasons (same position, similar age, value, and recent value and performance change), then use their realised value changes 1–3 seasons later to produce median, 10th and 90th percentile values. Return the shape in `project_plan.md` section 6.2, including `comparables` and `confidence` (lower when few comparables or little history). Use only information available at the forecast date.
> 2. A backtest comparing forecasts for past seasons with what actually happened, against a "value unchanged" baseline, submitted as a hypothesis in Developer 2's format (section 6.3).
> 3. `recommend_destinations(player_id, window=0)` in `recruitment/destinations.py`: rank clubs by a weighted compatibility score (affordability from `clubs.csv` estimated budget, positional need from `analyse_club()`, recruitment-profile fit, development fit), with plain-English reasons from real numbers. `window` 1 or 2 uses forecast values.
> 4. Update `recommend_players()` so development potential uses forecast growth.
> 5. `recruitment/backtest.py`: as of a past season, compare the value change of recommended players with random players of the same position and price band (many random draws), and report the gap with a confidence interval as a hypothesis result.
> 6. Endpoints: `GET /players/{player_id}/forecast`, `GET /players/{player_id}/destinations?window=0|1|2`.
>
> Rules: never invent stats or club interest; call budgets "estimated"; show uncertainty instead of single numbers; report reduced confidence when history is thin. Use mock `clubs.csv` and valuation history until Developer 1 delivers them.

---

## Part 4: Web app, API glue and AI research assistant (Developer 4)

**Objective:** Make the research visible and usable: four dashboards on real data, and an AI assistant that proposes hypotheses and explains findings strictly from the numbers.

**Responsibilities**

1. Replace mock data in `frontend/lib/api.ts` with real API calls. **Remove invented stats** (xG, progressive passes, duels won); show only what the API returns.
2. **Player valuation dashboard:** search, valuation history chart, predicted value with error band, 1–3 season forecast range, destinations now and later.
3. **Club recruitment dashboard:** club selector, positional needs, filters (budget, position, age), ranked targets with explanations.
4. **Custom player analysis:** form, then current value, forecast and destinations.
5. **AI research dashboard:** hypotheses with verdict badges (real / lucky / inconclusive), intervals, model comparison, error breakdowns, feature importance.
6. **AI research assistant (LLM):** proposes new hypotheses as configs limited to allowed models and features (sent to `POST /research/run`), and writes the research summary and scouting notes using only API numbers, keeping opinions visibly separate from measurements.
7. Player search and profile endpoints, and the custom-player endpoint that combines Developers 2 and 3.
8. Loading, empty and error states; a scripted demo flow.

**Deliverables:** working Next.js app; `backend/routes/players.py`, `backend/routes/assistant.py`; README setup and demo steps.

### Prompt for Developer 4's coding agent

> You own the web application and AI assistant for a football valuation research platform (24-hour hackathon, now at hour 8). Read `project_brief.md`, `project_plan.md` (sections 6 and 7) and `recruitment/INTEGRATION.md` first. Stack: Next.js, React, TypeScript, Tailwind, FastAPI backend, an LLM API.
>
> 1. Replace mock data in `frontend/lib/api.ts` with calls to the endpoints in `project_plan.md` section 7. Keep a mock mode behind an environment variable for offline work. Remove any statistic the API does not supply (xG, progressive passes, duels won).
> 2. Build four views: player valuation dashboard (value history chart, predicted value with error band, 1–3 season forecast range, destinations by window), club recruitment dashboard (needs, filters, ranked targets with reasons), custom player analysis, and AI research dashboard (hypotheses with real/lucky/inconclusive badges, confidence intervals, model comparison, error breakdowns, feature importance).
> 3. Add `backend/routes/players.py` (`GET /players?search=`, `GET /players/{player_id}`) reading Developer 1's tables, and `POST /custom-player/analyse` combining `predict_player_value()` with Developer 3's forecast and destinations.
> 4. Add `backend/routes/assistant.py`: `POST /assistant/hypotheses` asks the LLM to propose hypotheses as JSON configs restricted to allowed models and features (validate before sending to `POST /research/run`); `POST /assistant/summary` and `POST /assistant/scouting-report` write text using only numbers passed in, labelling opinions separately from measurements. Read the API key from an environment variable; never commit it.
> 5. Accessible controls, consistent spacing and typography, clear loading, empty and error states. Document setup, environment variables and demo steps in README.md.
>
> Build against mocks of the section 6 shapes from the start; don't wait for other parts.

---

## 6. Interfaces (agree before coding)

### 6.1 Data tables (Developer 1, used by everyone)

| File | Key | Main columns |
| --- | --- | --- |
| `data/cleaned_players.csv` | `player_id`, `season_start_year` | existing columns plus `club_id_at_season`, `club_name_at_season`, `league`, `seasons_available`, `valuations_available` |
| `data/processed/valuation_history.csv` | `player_id`, `date` | `market_value_in_eur`, `club_id` |
| `data/processed/clubs.csv` | `club_id`, `season_start_year` | `club_name`, `league`, `squad_market_value_eur`, `estimated_budget_eur`, `budget_method`, `median_signing_age`, `median_signing_fee_eur`, `signings_count` |
| `data/processed/transfers.csv` | `player_id`, `date` | `from_club_id`, `to_club_id`, `fee_eur` |

### 6.2 Python functions

| Owner | Function | Returns | Used by |
| --- | --- | --- | --- |
| 2 | `predict_player_value(player)` | `{"predicted_value", "currency", "model"}` (unchanged) | 3, 4 |
| 2 | `predict_player_value_with_error_band(player)` | adds an error band | 4 |
| 3 | `forecast_player_value(player_id, horizons=(1,2,3))` | see below | 3, 4 |
| 3 | `recommend_destinations(player_id, window=0)` | ranked clubs with compatibility and reasons | 4 |
| 3 | `recommend_players(requirements)`, `analyse_club(club)` | existing, see `recruitment/INTEGRATION.md` | 4 |

Forecast shape:

```json
{
  "player_id": 123,
  "current_value": 12000000,
  "currency": "EUR",
  "forecasts": [
    {"seasons_ahead": 1, "median": 15000000, "low": 9000000, "high": 22000000},
    {"seasons_ahead": 2, "median": 18000000, "low": 8000000, "high": 30000000}
  ],
  "comparables": 40,
  "confidence": "medium",
  "evidence": ["40 similar forwards aged 20-22 valued EUR 8-16m; median growth +25% after one season"]
}
```

### 6.3 Hypotheses and results (Developer 2's engine; Developers 3 and 4 submit)

```json
{
  "id": "H3",
  "question": "Is XGBoost more accurate than Random Forest?",
  "baseline":   {"model": "random_forest", "features": ["..."]},
  "challenger": {"model": "xgboost",       "features": ["..."]},
  "metric": "mae",
  "submitted_by": "research-engine"
}
```

Result (one per hypothesis in `research/reports/latest.json`):

```json
{
  "id": "H3",
  "question": "Is XGBoost more accurate than Random Forest?",
  "baseline_mae": 2100000,
  "challenger_mae": 1950000,
  "improvement_eur": 150000,
  "ci_95": [-40000, 330000],
  "seasons_won": "2/3",
  "p_value": 0.04,
  "p_adjusted": 0.16,
  "verdict": "lucky",
  "explanation": "Better on average and in 2 of 3 seasons, but not after correcting for 5 tests."
}
```

**Verdict rule:**
- **Real:** adjusted p < 0.05, the 95% interval excludes zero, and the challenger wins in at least two thirds of test seasons.
- **Lucky:** looks better (raw p < 0.05 or a better average) but fails any check above.
- **Inconclusive:** no meaningful difference either way.

## 7. API endpoints

Each developer owns their route file in `backend/routes/` and adds one `include_router` line to `backend/main.py`.

| Endpoint | Purpose | Owner |
| --- | --- | --- |
| `GET /players?search=` | Search players | 4 |
| `GET /players/{player_id}` | Profile, stats, valuation history | 4 |
| `GET /players/{player_id}/forecast` | 1–3 season value forecast | 3 |
| `GET /players/{player_id}/destinations?window=0` | Ranked destination clubs | 3 |
| `POST /custom-player/analyse` | Value, forecast, destinations for a custom player | 4 (calls 2, 3) |
| `GET /clubs`, `GET /clubs/{club}/needs` | Club list and positional needs (existing) | 3 |
| `POST /recommendations` | Club targets (existing) | 3 |
| `GET /positions` | Position labels (existing) | 3 |
| `GET /research/hypotheses`, `/experiments`, `/report` | Research results | 2 |
| `POST /research/run` | Run a validated hypothesis config | 2 |
| `POST /assistant/hypotheses`, `/summary`, `/scouting-report` | LLM assistant | 4 |

## 8. Schedule (hours 8–24)

| Hours | Everyone |
| --- | --- |
| 8–9 | Agree section 2 decisions and section 6 interfaces. Commit mocks of every shape. |
| 9–14 | Build independently against mocks. Developer 1 delivers clubs and valuation history by hour 11. |
| 14–17 | **Integration 1:** real data into the research engine, forecasts and destinations. First full `research/reports/latest.json`. |
| 17–20 | **Integration 2:** frontend on the real API; research dashboard shows real verdicts. End-to-end demo working by hour 20. |
| 20–22 | Test across clubs, positions and players; check every verdict and number shown is traceable. |
| 22–24 | Polish, write the demo script, rehearse. Code freeze at hour 23. |

## 9. Ways of working

- Work on your own branch. Before opening a PR: pull `main` into your branch, fix conflicts there, run all tests (`python -m pytest data/tests valuation/tests recruitment/tests backend/tests`), then push and open a PR. Matthew merges.
- Don't edit another developer's folder; ask them. Flag interface changes in the team chat before merging.
- Never commit secrets (LLM keys go in `.env`) or large generated data.

## 10. Most important points

1. **Real or lucky is the winning feature.** Every result needs a verdict with the evidence behind it, including honest "lucky" and "inconclusive" findings. "The simple baseline beat XGBoost" is a great finding if it's shown rigorously.
2. **Mocks first, real data second.** Nobody waits for anybody.
3. **A working end-to-end demo by hour 20**, leaving four hours to fix and rehearse.
