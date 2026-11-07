# Project plan 3: fix the audit's errors and close the gaps with the brief

Follows [`project_plan2.md`](project_plan2.md) and the audit of `main` on 2026-11-07. Work happens on `main`, one milestone at a time.

**Rules:**
- Test-first where behaviour changes.
- Commit at each checkpoint where `python -m pytest -q`, `npx next build` and `npx next lint` all pass.
- Tick a milestone only after its checks pass and its endpoints have been exercised on real data.
- Never invent statistics. The real, lucky and inconclusive rules are unchanged.

## Starting point

All 206 tests pass and the frontend builds. Every Developer 3 endpoint works on real data, and R1 and R2 are in the research report.

**Open errors from the audit:**

| # | Problem | Brief section |
| --- | --- | --- |
| E1 | Every player's predicted value is a constant €3.0m. The model is the previous-valuation baseline, but `/players` reads `cleaned_players.csv`, which has no previous valuation, so the model falls back to the training median. | §1 |
| E2 | Custom analysis returns the same €3.0m, with no forecast and no destinations. | §7 Custom Player Analysis |
| E3 | `ResearchDetail.tsx` isn't mounted, so per-season evidence, error breakdowns, feature importance and limitations aren't shown. | §5 Stage 3–5, §7 |
| E4 | The assistant returns 503 whenever Ollama isn't running, so the assistant demo step fails. | §5 |
| E5 | `/research/allowed` is defined twice. | — |
| E6 | `project_brief.md` line 5 still says "top five football leagues". | §6 |
| E7 | The README is missing the backtest command and the smoke demo. `.DS_Store` files are committed. Player search needs exact accents. | AGENTS.md |

**Gaps with the brief:**

| # | Gap | Brief section |
| --- | --- | --- |
| G1 | The player dashboard has no season-by-season performance trajectory, and no forecast evidence or confidence. | §7 Player Valuation |
| G2 | The club dashboard doesn't show predicted development in market value, and the position is a free-text field. | §7 Club Recruitment |
| G3 | Error analysis doesn't name systematic weaknesses (for example, over-valuing a particular age band). | §5 Stage 4 |
| G4 | Every assistant hypothesis gets the id `assistant-1`, so each new run overwrites the previous one in the report. | §5 Stage 1 |

## Milestone 1: correct numbers (demo-critical)

- [x] **1.1 Real predicted values for players in the data (E1).**
  - Profiles and search results are valued using the serving row in `data/processed/valuation_players.csv`, which has the previous valuation, its date and the cutoff.
  - *Accept:* two different players get different predicted values, and Kökçü's predicted value is his previous valuation, not €3.0m.
- [x] **1.2 Custom players are valued honestly (E2).**
  - An optional `previous_value` (with its date) uses the selected baseline model.
  - Without it, a statistics-only model makes the estimate, labelled as such, with its own validation error band.
  - Never return the training median.
  - *Accept:* different statistics give different values, and the response names the model used.
- [x] **1.3 Custom analysis includes a forecast and destinations (E2).**
  - `/custom-player/analyse` calls `recruitment.analyse_custom_profile` for windows 0–2.
  - An invalid position returns 422.
  - *Accept:* the response has `forecasts` and `destinations` for windows 0, 1 and 2.
- [x] **1.4 Remove the duplicate `/research/allowed` route (E5).**
  - *Accept:* exactly one route is registered for that path.

**Files:** `valuation/serving.py`, `backend/routes/players.py` and tests.

## Milestone 2: dashboards match brief §7

- [x] **2.1 Mount `ResearchDetail` (E3).** Each result can be expanded to show per-season evidence, the final season, the chance baseline, the best model's error breakdowns and feature importance, and the limitations. *Accept:* the build passes, and the research page receives `best_model`.
- [x] **2.2 Player dashboard (G1, E7).**
  - The profile returns `season_stats` (minutes, goals, assists and season value for each season), shown as a trajectory table.
  - The forecast shows confidence and evidence, and explains `insufficient_data`.
  - Destinations show their compatibility score.
  - Search ignores accents ("Kokcu" finds Kökçü).
  - *Accept:* route tests and a check on real data.
- [x] **2.3 Club dashboard (G2).**
  - Positions come from a dropdown filled by `/positions`.
  - Each recommendation includes `forecast_growth_pct` (predicted development) and its current market value.
  - *Accept:* a recruitment test and the UI build.
- [x] **2.4 Custom analysis UI (E2).** Position dropdown, optional previous value, the model used, forecast ranges, and destinations for windows 0–2. *Accept:* the build passes, and the custom endpoint works on real data.

**Files:** `frontend/app/page.tsx`, `frontend/lib/api.ts`, `backend/routes/players.py`, `recruitment/recruitment_engine.py`.

## Milestone 3: research assistant and error analysis (brief §5)

- [x] **3.1 The assistant works offline (E4).**
  - If Ollama can't be reached, the summary and scouting report fall back to a template built only from the supplied numbers, labelled `source: "template"`.
  - The hypothesis proposal falls back to the first allowed configuration not yet tested.
  - *Accept:* the endpoints return 200 with Ollama stopped, and the text contains only supplied numbers.
- [x] **3.2 Unique assistant hypothesis ids (G4).** The id is derived from the configuration (for example `assistant-xgboost-3f2a`), so new runs add to the report instead of overwriting. *Accept:* two different configurations get two different ids.
- [x] **3.3 Systematic error findings (G3).**
  - `research/findings.py` derives findings from the best model's breakdowns: the group with the worst error and the largest over- or under-valuation per dimension.
  - Findings are stated in plain English with their row counts, and small groups are skipped.
  - They're added to the report as `error_findings` and shown in `latest.md` and the UI.
  - *Accept:* unit tests on synthetic breakdowns, and the real report has findings.

**Files:** `backend/routes/assistant.py`, `research/findings.py`, `research/report.py`, `frontend/components/ResearchDetail.tsx`.

## Milestone 4: brief consistency, documentation and checks

- [x] **4.1 Brief wording (E6).** Line 5 names the six domestic competitions.
- [x] **4.2 README (E7).** Run order (data, train, research, backtest, API, frontend), the smoke demo, the assistant's offline behaviour, and every environment variable.
- [x] **4.3 Housekeeping (E7).** Remove the committed `.DS_Store` files and ignore them.
- [x] **4.4 End-to-end check.** Run the full test suite, the frontend build and lint, and the demo journey on real data. Record the results below.

## Results

The results are recorded below as each milestone completes.

**Milestone 1 (done).**
- `pytest`: 215 passed.
- On real data, Orkun Kökçü's predicted value is €30m (PreviousValueBaseline, as of 2025-06-30). It was €3.0m before; €25m is his current market value. Himad Abdelli's is €5m.
- Custom profiles on real data, about 2 seconds each:

  | Profile | Predicted value | Model |
  | --- | --- | --- |
  | 21, 2,800 minutes, 12 goals, 8 assists | €13.5m | StatisticsOnlyXGBoost |
  | 30, 600 minutes, no goals or assists | €2.1m | StatisticsOnlyXGBoost |
  | Previous value €12m | €12.0m | PreviousValueBaseline |

  Each one returns forecasts and 174 destinations for windows 0, 1 and 2.
- An unknown position returns 422. `/research/allowed` is registered once.

**Milestone 2 (done).**
- `pytest`: 219 passed. `next build` and `next lint` both clean.
- Search for "kokcu" returns Orkun Kökçü and Ozan Kökcü.
- Kökçü's profile has 7 seasons of `season_stats`; the latest is 2024/25: 3,643 minutes, 11 goals, 7 assists, €30m at season end.
- **Also fixed: the shortlist had the same constant-value bug as E1.** `recruitment/valuation.py` now values candidates from their serving row.
  - Arsenal FC, Central Midfield, budget €35m: 10 recommendations with 9 distinct predicted values, in 0.9 seconds. Each recommendation has its market value and one-season forecast growth (for example Kodai Sano +41.7%).
- The research page now has an expandable `ResearchDetail` for each result, with the best model's breakdowns, feature importance and limitations.
- The custom analysis page shows the model used, the forecast table and destinations for windows 0–2.

**Milestone 3 (done).**
- `pytest`: 230 passed. `next build` and `next lint` both clean.
- **The assistant works with Ollama stopped.**
  - `/assistant/summary`, `/assistant/scouting-report` and `/assistant/hypotheses` all return 200 with `source: "template"`.
  - The text restates only the supplied numbers, with "Measured" and "Opinion" kept separate.
  - Also fixed: the frontend's scouting-report call was missing the `data` wrapper the endpoint requires.
- **Hypothesis ids are stable per configuration**, for example `assistant-xgboost-9da597`, so new configurations add to the report instead of overwriting.
- **Error findings.** `research/findings.py` adds `error_findings` to the report and a "Systematic errors" section to `latest.md`. The real report was rebuilt from its existing results without rerunning any experiments, and every verdict is unchanged. The six findings:
  - Value range 20m+: the largest errors (MAE €4.92m against €1.54m overall), and undervalued by €781k on average.
  - Age band up to 21: MAE €2.50m, and undervalued by €1.28m on average.
  - League GB1: the largest error by league (€2.59m).
  - League ES1: the most biased league.

**Milestone 4 (done).**
- `project_brief.md` line 5 now names the six domestic leagues.
- **README:**
  - The full run order, adding the missing `valuation.prepare_data` step and `recruitment.backtest`.
  - The smoke demo command.
  - The assistant's offline behaviour.
  - Removed the unused `RECRUITMENT_VALUATION_HISTORY_CSV`.
  - Corrected the routes: window 0–2, plus `/research/allowed` and `/status`.
- `.DS_Store` files are untracked and now ignored. Fixed the module path in the smoke demo's docstring.
- **End-to-end check:**
  - `python -m data.smoke_demo --skip-research-run`: all 15 routes pass on real data, with Ollama stopped.
  - `pytest`: 230 passed. `next build` and `next lint` both clean.

**Still to do (outside this plan):**
- A live `POST /research/run` from the UI (skipped so the report isn't rewritten).
- Clicking through the frontend in a browser.
- A live Ollama run.
- Teammates should review the changes to their folders: `valuation/serving.py` (Developer 2), `research/findings.py` and `research/report.py` (Developer 2), and `frontend/` and `backend/routes/assistant.py` (Developer 4).
