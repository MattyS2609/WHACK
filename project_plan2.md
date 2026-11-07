# Project audit and remaining work

Audit of `main` at `fb49d9c` against [`project_plan.md`](project_plan.md), 2026-11-07. This is analysis only; no code was changed.

**Developers as in `project_plan.md`:** 1 Data · 2 Valuation and research · 3 Future values and transfers · 4 Web app and assistant. Matthew merges PRs.

**Sizes:** S is under 1 hour, M is 1–3 hours, L is more than 3 hours.

## 1. Summary

- **Back end:** about 80% built. Every Developer 1–3 deliverable exists on `main`, and every planned endpoint is mounted. **Front end:** about 40% built. All four views exist, but most panels are thin or show placeholder data.
- **Tests:** `pytest` has 146 passing and **9 failing**. The front end's `next build` and `next lint` both pass.
- **Biggest risk 1:** `valuation/saved_model.joblib` is committed as an **empty file**. Custom analysis predicts €0, and recruitment falls back to market value.
- **Biggest risk 2:** `POST /recommendations` takes **about 68 seconds** on real data, so the Club recruitment view will appear frozen during the demo.
- **Biggest risk 3:** the front end shows invented forecasts and destinations. It never loads a player's profile, forecast or destinations, so real-mode valuation pages are mostly empty.

## 2. Checks run

| Check | Result |
| --- | --- |
| `python -m pytest -q` (with the macOS `DYLD_LIBRARY_PATH` fix) | 146 passed, 9 failed |
| 8 failures in `data/tests/test_pipeline_integration.py`, `valuation/tests/test_historical_features.py` and `valuation/tests/test_improved_training.py` | `ValueError: filtered appearances is missing required columns: player_club_id`, raised at `data/data_pipeline.py:118`. The pipeline now requires this column ([data/data_pipeline.py:200](data/data_pipeline.py#L200)), but the fixtures in these tests don't include it. |
| 1 failure: `backend/tests/test_recruitment_routes.py::test_player_forecast_endpoint_returns_forecast_shape` | Returns 404. The route calls `forecast_player_value(player_id)` without the injected `players` ([backend/routes/recruitment.py:72-74](backend/routes/recruitment.py#L72-L74)), so it reads the real data instead of the test fixture. |
| `cd frontend && npm ci && npx next build && npx next lint` | Build succeeds; no lint warnings or errors. npm warns that `next@14.2.33` has a known security vulnerability. |
| Endpoint calls on real data (FastAPI `TestClient`) | Results in section 4 |
| Secrets scan (`git grep` for key patterns, tracked `.env` files) | None found |

## 3. Branches

| Branch | Unmerged commits | Status |
| --- | --- | --- |
| `origin/feat/developer-2-research-engine` and the local copy | 1 merge commit (`aace95d`, merging `futureVals` into the branch) | Dev 2's work is **already on `main`** through `futureVals`. The branch has nothing new and can be deleted. |
| `origin/dataCorrection` | 1 (`e5e2f18`) | Superseded: `data_pipeline.py`, `SCHEMA.md` and `data/tests` are identical to `main`. Can be deleted. |
| `data-pipeline`, `frontend`, `frontend3`, `futureVals`, `recruitment` | 0 | Fully merged |

## 4. Checklist

| Item | Owner | Status | Evidence | Gap |
| --- | --- | --- | --- | --- |
| League decision (Serie A / IT1) | Team / 1 | **Missing** | [data/data_pipeline.py:31](data/data_pipeline.py#L31) lists L1, ES1, GB1, FR1, NL1, PO1 | The brief says the top five leagues ([project_brief.md:171-176](project_brief.md#L171-L176)). Either the data or the brief must change. |
| "Does not assume minutes played" sentence | Team | **Missing** | [project_brief.md:181](project_brief.md#L181) | Delete the sentence, as decided in plan section 2. |
| Club and league at each season | 1 | Done | `cleaned_players.csv` has `club_id_at_season`, `club_name_at_season` and `league`; test `test_season_club_uses_most_appearances_and_domestic_league` | — |
| `valuation_history.csv` | 1 | Done | Columns `player_id, date, market_value_in_eur, club_id` | — |
| `clubs.csv` with estimated budget | 1 | Done | 2,082 rows; `estimated_budget_eur` is 1.6% empty; test `test_club_budget_ignores_transfers_on_or_after_season_cutoff` | — |
| `transfers.csv` | 1 | Done | Columns match plan section 6.1 | — |
| Data-quality flags | 1 | Done | `seasons_available`, `valuations_available`; test `test_quality_flags_count_only_information_available_at_cutoff` | — |
| `SCHEMA.md` current | 1 | Done | [data/SCHEMA.md:26-28](data/SCHEMA.md#L26-L28) | — |
| Data tests pass | 1 | **Broken** | 8 tests fail (section 2) | Fixtures lack `player_club_id`. |
| Large generated data not committed | 1 | **Partial** | About 60 MB of `data/processed/*.csv` is tracked | Plan section 9 says not to commit this. Keep it only if the team chooses to (open question 3). |
| `predict_player_value()` stable | 2 | **Broken** | `valuation/saved_model.joblib` is a tracked file of **0 bytes**; the call raises `FileNotFoundError` | Retrain, then either commit the model or build it in the setup steps. |
| `predict_player_value_with_error_band()` | 2 | Partial | [valuation/prediction.py:115](valuation/prediction.py#L115) | Code exists, but fails without a model. |
| Experiment runner | 2 | Done | `research/experiments.py`, 6 files in `research/experiments/exp-*.json` | — |
| H1–H5 | 2 | Done | `research/hypotheses.py`, `research/reports/latest.json` | — |
| Walk-forward over 4 seasons, plus a final season | 2 | Done | `research/config.py:24-25` | — |
| Real-or-lucky statistics, Holm, verdict | 2 | Done | `research/statistics.py`; H1, H3 and H5 are real; H2 and H4 are not supported | The p-value comes from a paired permutation test rather than shuffled targets (a documented change). |
| Breakdowns and feature importance | 2 | Done | `research/analysis.py`; `best_model` in `latest.json` | Not shown in the UI. |
| `latest.json` and `latest.md` | 2 | Done | Data hash `f28dfb58…` matches the current CSV | [research/README.md:24](research/README.md#L24) says 31,015 snapshots; the report says 10,191. Fix the README. |
| `/research/*` routes | 2 | Done | [backend/routes/research.py](backend/routes/research.py); 7 tests pass | — |
| Dev 3's hypotheses in the research report | 2 + 3 | **Missing** | `latest.json` contains only H1–H5 | The forecast and recommendation backtests ([recruitment/backtest.py:50](recruitment/backtest.py#L50), [recruitment/backtest.py:109](recruitment/backtest.py#L109)) are never added. Their ids `H3-forecast` and `H3-recommendations` also clash with H3. |
| `forecast_player_value()` | 3 | Done | [recruitment/forecasting.py:16](recruitment/forecasting.py#L16) | `current_value` (€5.5m) disagrees with the profile's `market_value` (€0.4m) for player 83002. |
| Forecast backtest | 3 | Partial | `backtest_forecasts` | Not submitted to the research engine. |
| `recommend_destinations()`, windows 0–2 | 3 | Partial | [recruitment/destinations.py:32](recruitment/destinations.py#L32) | Returns 404 for searchable players outside `current_players` (for example 83002), and uses `rows.iloc[0]` rather than the latest season. |
| Shortlist uses forecast growth | 3 | Done, but **too slow** | [recruitment/recruitment_engine.py:141-145](recruitment/recruitment_engine.py#L141-L145) | Runs one forecast per candidate: `POST /recommendations` took 67–68 seconds. |
| Recommendation backtest | 3 | Partial | `backtest_recommendations` | Not submitted to the research engine. |
| `/players/{id}/forecast`, `/destinations` | 3 | Partial | [backend/routes/recruitment.py:71-84](backend/routes/recruitment.py#L71-L84) | The forecast route ignores injected data (the failing test above). |
| Real API in `api.ts`; invented stats removed | 4 | Partial | [frontend/lib/api.ts](frontend/lib/api.ts) | Mock mode is on by default. `getPlayer` is never called. |
| Player valuation dashboard | 4 | **Partial** | [frontend/app/page.tsx](frontend/app/page.tsx), `Valuation` | In real mode, history, forecast and error band are empty (search results only). Destinations are never shown. No proper chart. |
| Club recruitment dashboard | 4 | Partial | `Recruitment` | Club is a free-text field defaulting to "Arsenal" (the real name is "Arsenal FC"). No needs panel. Reasons aren't shown. No error state. Nothing indicates the 68-second wait. |
| Custom player analysis | 4 | **Broken** | [backend/routes/players.py:58-109](backend/routes/players.py#L58-L109) | Forecasts are hard-coded multipliers (×1.15) and the destination is always "Arsenal". With no model, the value is €0. |
| AI research dashboard | 4 | Partial | `Research` | Shows verdict, MAE, interval and adjusted p only. Missing: seasons won, per-season results, `outcome`, chance baseline, breakdowns, feature importance and limitations. |
| AI assistant: propose hypotheses | 4 | **Partial** | [backend/routes/assistant.py:61-70](backend/routes/assistant.py#L61-L70) | Doesn't call the LLM; it echoes the input. Its allowed-features list differs from `research/config.py`. No UI. Never sent to `POST /research/run`. |
| AI assistant: summary and scouting report | 4 | Partial | `/assistant/summary`, `/assistant/scouting-report` | The endpoints work (mock text by default). `generateScoutingReport` is never used in the UI, and there is no research summary in the UI. |
| `/players`, `/players/{id}` | 4 | Partial | [backend/routes/players.py:36-55](backend/routes/players.py#L36-L55) | `predicted_value` copies the market value. Search shows the first row rather than the latest season (league L1 in search, FR1 in the profile). |
| Duplicate routes | 4 | **Broken** | [backend/routes/players.py:71-92](backend/routes/players.py#L71-L92) duplicates the recruitment routes | They never run, because the recruitment router is mounted first. Remove them. |
| Loading, empty and error states | 4 | Partial | `page.tsx` | Errors are swallowed (`.catch(() => setPlayers([]))`). |
| README: setup, environment variables, demo | 1 / all | Partial | [README.md](README.md) | Missing: the research run step, `ASSISTANT_MOCK_MODE`, `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_API_URL`, `FRONTEND_ORIGINS`, `RECRUITMENT_CLUBS_CSV`, `VALUATION_MODEL_PATH`, and the macOS `DYLD_LIBRARY_PATH` note. The `/research` routes aren't listed. |
| `GLOSSARY.md`, `docs/adr/` | All | **Missing** | Neither exists; `AGENTS.md` refers to both | — |
| No secrets committed | All | Done | Scan clean | — |

## 5. Integration and demo walkthrough

**Integration**

- **All routers are mounted** ([backend/main.py:27-30](backend/main.py#L27-L30)). `players.py` and `recruitment.py` both define `/players/{id}/forecast` and `/destinations`; the recruitment versions win.
- **`api.ts` and the back end:**
  - Paths match.
  - `toPlayer` expects `forecasts`, `destinations` and `historical_error_band` on the profile, but `/players/{id}` returns none of them. They have to be fetched separately.
  - `ResearchResult` lacks `outcome`, `seasons_won_count`, `per_season` and `chance_baseline`.
- **Assistant and `POST /research/run`:** the shape is compatible (tested in `backend/tests/test_research_routes.py`), but nothing connects the two.
- **Naming:**
  - Plan section 6.3 uses `seasons_won: "2/3"`, and the report does the same. That matches.
  - The front end's position labels ("Central Midfield") match `/positions`.
  - Club names are the full Transfermarkt names ("Arsenal FC"), but the UI and mocks use short names.

**Demo journey** (the [README.md](README.md) demo flow, with mock mode off)

| Step | Result | Detail |
| --- | --- | --- |
| 1. Search a player and view value history, error band and forecast | **Broken** | Search works (0.1 seconds). Selecting a player shows no history, error band or forecast, and no destinations. |
| 2. Club recruitment shortlist | **Broken for a demo** | The endpoint works, but takes about 68 seconds. Typing "Arsenal" silently analyses a club that doesn't exist. |
| 3. Custom analysis | **Broken** | €0 value (no model), invented forecast, fixed "Arsenal" destination. |
| 4. AI research verdicts | **Working** | `/research/report` returns 5 verdicts that render. Detail panels are missing. |
| 5. Assistant proposes and tests a hypothesis | **Not built** | No UI, no LLM call, no connection to `POST /research/run`. |

## 6. Four chunks

**Merge order:**
1. Chunk 2: model artifact and the hypothesis interface.
2. Chunk 3: fast recommendations and correct forecasts and destinations.
3. Chunk 1: tests, data and docs. It can merge at any point.
4. Chunk 4: UI, after 2 and 3 provide real data.

**Agree first:**
- The shape of an "external hypothesis result" (section 6, task 2.2).
- The `GET /research/allowed` response.
- That `/players/{id}` returns the **latest season's** `market_value`, used consistently by forecasts.

**Shared files, so coordinate:**
- `frontend/app/page.tsx`, used by chunks 2 and 4. Chunk 2 adds a separate component, and only Chunk 4 edits `page.tsx`.
- `backend/main.py`, one line each.
- `README.md`, owned by Chunk 1; the others send their lines to Developer 1.

### Chunk 1: Data, tests and demo readiness (Developer 1)

**Branch:** `fix/data-tests-and-docs`. **Files:** `data/`, `data/tests/`, `valuation/tests/` (fixtures only), `project_brief.md`, `README.md`, `GLOSSARY.md`, `docs/adr/`, a new `scripts/smoke_demo.py`. **Depends on:** nothing. **Feeds:** everyone.

1. **(S)** Add `player_club_id` to the appearance fixtures so the 8 failing tests pass. *Accept:* those 8 tests pass.
2. **(S)** Record the league and minutes decisions in `docs/adr/0001-league-scope.md`, and edit [project_brief.md:171-181](project_brief.md#L171-L181) to match. *Accept:* the brief and `ALLOWED_COMPETITIONS` agree.
3. **(M, only if the team chooses IT1)** Add IT1 to the pipeline, regenerate the data and tell Developers 2 and 3 to re-run. *Accept:* pipeline tests pass; `pipeline_report.json` lists IT1.
4. **(M)** Write `scripts/smoke_demo.py`: it calls every demo endpoint on real data and prints status and timing. *Accept:* one command shows each demo step as pass or fail.
5. **(S)** Update `README.md`:
   - one setup path (`venv`, data, `valuation.train_model`, `research.run`, `uvicorn`, `npm`)
   - every environment variable listed in section 4
   - the macOS fix
   - all routes
   - the demo script

   *Accept:* a fresh clone reaches the demo by following the README.
6. **(S)** Write `GLOSSARY.md`: snapshot, walk-forward, final season, verdict, outcome, estimated budget, window, comparables.
7. **(S, nice-to-have)** Ask before deleting the stale branches `dataCorrection` and `feat/developer-2-research-engine`.

> **Prompt for Developer 1's agent:**
> You are Developer 1 (data) on WHACK. Read `AGENTS.md`, `project_plan.md`, and `project_plan2.md` Chunk 1 first. Work on branch `fix/data-tests-and-docs`, only in the files Chunk 1 lists. Do these tasks in order:
> 1. Fix the 8 tests failing on missing `player_club_id`.
> 2. Record the league and minutes decisions as an ADR, and make `project_brief.md` match. If the team chose IT1, add it to the pipeline and regenerate.
> 3. Add `scripts/smoke_demo.py`, which exercises every demo endpoint on real data and reports status and time.
> 4. Make `README.md` complete: setup, environment variables, routes, macOS `DYLD_LIBRARY_PATH` note, demo steps.
> 5. Add `GLOSSARY.md`.
>
> Run `python -m pytest -q` after each task, and commit at each checkpoint only when the tests pass. Never push to or merge into `main`. Before opening a PR, merge `main` into your branch and re-run the tests. Ask the user before every push.

### Chunk 2: Model artifact and the research engine as a shared service (Developer 2)

**Branch:** `feat/research-integration`. **Files:** `valuation/`, `research/`, `backend/routes/research.py`, new `frontend/components/ResearchDetail.tsx`. **Depends on:** Chunk 1, task 3, if the data changes. **Feeds:** Chunks 3 and 4.

1. **(S)** Run `python -m valuation.train_model` and commit a real `saved_model.joblib` (or remove it from git and generate it in the setup steps; open question 3). Add a test that loads it. *Accept:* `predict_player_value_with_error_band({...})` returns a non-zero value with a band.
2. **(M)** Accept **external hypothesis results**: a function `record_external_result(result)` that validates a precomputed comparison (`improvement_eur`, per-season results, `ci_95`, `p_value`) and adds it to the report under Holm. Agree its shape with Developer 3. *Accept:* Developer 3's two backtests appear in `latest.json` with verdicts. Tests cover malformed input.
3. **(S)** Add `GET /research/allowed`, returning the allowed models, features and hyperparameter ranges from `research/config.py`. *Accept:* route test; Developer 4's assistant uses it.
4. **(S)** Fix the snapshot count in [research/README.md:24](research/README.md#L24). After the data is final, re-run `python -m research.run` and commit the report.
5. **(M)** Build `frontend/components/ResearchDetail.tsx` for one result: per-season wins, `outcome`, chance baseline, final season, plus `best_model` breakdowns and feature importance as accessible tables. Export the types for `api.ts`. *Accept:* `next build` and `next lint` pass. Developer 4 can drop it into `page.tsx`.
6. **(S, nice-to-have)** Make `POST /research/run` fast enough for a live demo by caching each experiment, or document how long it takes.

> **Prompt for Developer 2's agent:**
> You are Developer 2 (valuation and research) on WHACK. Read `AGENTS.md`, `project_plan.md` sections 1 and 6.3, `research/README.md`, and `project_plan2.md` Chunk 2 first. Work on branch `feat/research-integration`, only in `valuation/`, `research/`, `backend/routes/research.py` and `frontend/components/ResearchDetail.tsx`. Do not edit `frontend/app/page.tsx`.
> 1. Train and ship a working valuation model artifact, with a test.
> 2. Add `record_external_result()` so precomputed comparisons from `recruitment/backtest.py` join the report and the Holm correction. Agree the shape with Developer 3 first, and test validation.
> 3. Add `GET /research/allowed`.
> 4. Fix the README count, and re-run the research report on the final data.
> 5. Build `ResearchDetail.tsx` for Developer 4 to mount.
>
> Run `python -m pytest -q` (and `next build`/`next lint` for task 5), and commit at each checkpoint only when the tests pass. Never push to or merge into `main`. Before opening a PR, merge `main` into your branch and re-run the tests. Ask the user before every push.

### Chunk 3: Fast, consistent transfer intelligence (Developer 3)

**Branch:** `fix/recruitment-speed-and-forecasts`. **Files:** `recruitment/`, `backend/routes/recruitment.py`, `backend/tests/test_recruitment_routes.py`. **Depends on:** Chunk 2, task 2, for submitting results. **Feeds:** Chunk 4.

1. **(L)** Bring `POST /recommendations` under 5 seconds on real data. Precompute comparable pairs once per dataset (with caching), and forecast only the top-N candidates by other scores. *Accept:* a timing test or the smoke script shows under 5 seconds; the ranking tests still pass.
2. **(S)** Pass the injected `players` to `forecast_player_value` and `recommend_destinations` in the routes. *Accept:* `test_player_forecast_endpoint_returns_forecast_shape` passes.
3. **(M)** Make forecasts and destinations use the player's **latest season**, and the same `market_value` as `/players/{id}`. Return a clear "insufficient data" result instead of a 404 for players outside current clubs. *Accept:* player 83002 returns the same current value from profile and forecast, and destinations return 200.
4. **(M)** Add `analyse_custom_profile(profile)` to `recruitment/`, returning forecasts and destinations for a player who isn't in the data, so Developer 4 can remove the invented values. *Accept:* tests on a fixture profile.
5. **(M)** Rename the backtest ids (for example `R1-forecast`, `R2-recommendations`) and submit both results through Developer 2's `record_external_result`. *Accept:* both appear in `latest.json` with verdicts.
6. **(S)** Update `recruitment/INTEGRATION.md` with the new function and the response for insufficient data.

> **Prompt for Developer 3's agent:**
> You are Developer 3 (future values and transfers) on WHACK. Read `AGENTS.md`, `project_plan.md` sections 6.2–7, `recruitment/INTEGRATION.md`, and `project_plan2.md` Chunk 3 first. Work on branch `fix/recruitment-speed-and-forecasts`, only in `recruitment/`, `backend/routes/recruitment.py` and its tests. Work test-first.
> 1. Make `POST /recommendations` return in under 5 seconds on the real data (cache comparables; forecast only shortlisted candidates).
> 2. Pass the injected `players` through the forecast and destinations routes.
> 3. Base forecasts and destinations on the player's latest season, using the same market value as `/players/{id}`. Return an "insufficient data" result instead of a 404.
> 4. Add `analyse_custom_profile(profile)` for custom players.
> 5. Rename the backtest ids, and submit them via Developer 2's `record_external_result` (agree the shape first).
> 6. Update `INTEGRATION.md`.
>
> Never invent statistics, and label budgets as estimated. Run `python -m pytest -q`, and commit at each checkpoint only when the tests pass. Never push to or merge into `main`. Before opening a PR, merge `main` into your branch and re-run the tests. Ask the user before every push.

### Chunk 4: A real-data front end and a working assistant (Developer 4)

**Branch:** `feat/frontend-real-data`. **Files:** `frontend/app/page.tsx`, `frontend/lib/api.ts`, `backend/routes/players.py`, `backend/routes/assistant.py`, new `backend/tests/test_players_routes.py`. **Depends on:** Chunks 2 and 3. Build against their agreed shapes first. **Feeds:** the demo.

1. **(S)** In `players.py`:
   - Delete the duplicate forecast and destinations routes.
   - Make search use each player's latest season.
   - Set `predicted_value` from `predict_player_value_with_error_band`, and return `historical_error_band`.

   *Accept:* new route tests.
2. **(M)** Make `/custom-player/analyse` call `predict_player_value_with_error_band` and Developer 3's `analyse_custom_profile`, removing the multipliers and the fixed "Arsenal". *Accept:* no hard-coded numbers remain in `players.py`.
3. **(M)** Player valuation view: when a player is selected, call `getPlayer`, `/forecast` and `/destinations?window=0|1|2`. Show the value history and forecast range, and a destinations list with window tabs. *Accept:* with mock mode off, every panel shows real data or a clear empty state.
4. **(M)** Club recruitment view:
   - A club dropdown filled from `/clubs`, plus a needs panel from `/clubs/{club}/needs`.
   - Show reasons on each target.
   - A loading message for long waits, and visible errors.

   *Accept:* "Arsenal FC" produces a ranked list with reasons.
5. **(M)** Research view: mount Developer 2's `ResearchDetail`, show `outcome` and seasons won, and add an assistant panel. The panel works in three steps:
   - `/assistant/hypotheses` produces a config, validated against `GET /research/allowed`.
   - `POST /research/run` tests it.
   - The new verdict and `/assistant/summary` text are shown.

   *Accept:* a proposed hypothesis runs end to end in the UI.
6. **(S)** Make `/assistant/hypotheses` call the LLM when `ASSISTANT_MOCK_MODE=false`, constrained to the allowed list. Keep the mock path.
7. **(S)** Show errors instead of swallowing them. Set mock mode off for the demo. Show the scouting report button on the player page.
8. **(S, nice-to-have)** Upgrade `next` past the security advisory.

> **Prompt for Developer 4's agent:**
> You are Developer 4 (web app and assistant) on WHACK. Read `AGENTS.md`, `project_plan.md` sections 6–7, `recruitment/INTEGRATION.md`, `research/README.md`, and `project_plan2.md` Chunk 4 first. Work on branch `feat/frontend-real-data`, only in `frontend/app/page.tsx`, `frontend/lib/api.ts`, `backend/routes/players.py`, `backend/routes/assistant.py` and their tests.
> 1. Clean up `players.py`: no duplicate routes, use the latest season, real predicted value and error band.
> 2. Rebuild `/custom-player/analyse` on `predict_player_value_with_error_band` and `analyse_custom_profile`, with no invented numbers.
> 3. Wire the player view to the profile, forecast and destination endpoints (windows 0–2).
> 4. Club recruitment: club dropdown from `/clubs`, needs panel, reasons, loading and error states.
> 5. Research view: mount `ResearchDetail`, and add the assistant flow (propose, validate against `/research/allowed`, run, show verdict and summary).
> 6. Make the real LLM path work behind `ASSISTANT_MOCK_MODE`, reading the key only from the environment.
>
> Show only numbers the API returns. Keep controls accessible, with clear loading, empty and error states. Run `python -m pytest -q`, `npx next build` and `npx next lint`, and commit at each checkpoint only when they pass. Never push to or merge into `main`. Before opening a PR, merge `main` into your branch and re-run the checks. Ask the user before every push.

**Effort:**
- Chunk 1: about 3.5–6.5 hours (with or without IT1).
- Chunk 2: about 5 hours.
- Chunk 3: about 6 hours.
- Chunk 4: about 8 hours, since it carries the demo-critical UI.

If Chunk 1 finishes early, Developer 1 should take Chunk 4, task 4 (Club recruitment view) after agreeing with Developer 4.

## 7. Open questions

| Question | Recommendation |
| --- | --- |
| 1. Add Serie A (IT1), or change the brief? | **Change the brief** to the six leagues the data has. Adding IT1 means regenerating all the data and re-running the research late in the hackathon. |
| 2. Should the demo use real data or mock mode? | **Real data**, with mock mode kept only as an offline fallback. The research verdicts are the main feature, and they only exist in real data. |
| 3. Commit generated data and the model, or build them in setup? | **Commit the model artifact** (small, needed by every demo step) and keep the processed CSVs this time to protect the demo. Note it as a known limitation, and remove the CSVs after the hackathon. |
| 4. Which LLM provider, and who holds the key? | Keep the current OpenAI-compatible variables in `assistant.py`. One person holds the key in `.env` on the demo machine, with `ASSISTANT_MOCK_MODE=true` as the fallback. |
| 5. How should the brief's "lucky" verdict appear when none of the real results is lucky? | Show the honest result. On the research page, explain that H2 looked better in the final season but won only 1 of 4 test seasons. That is the "one good season misleads" story. |
