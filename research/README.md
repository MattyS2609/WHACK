# Research engine (Developer 2)

Tests hypotheses about player valuation on seasons the models never saw, and labels each result **real**, **lucky**, **rejected** or **inconclusive**.

## Run

From the repository root, after building the data (see `valuation/README.md`):

```sh
python -m pip install -r requirements.txt
python -m data.data_pipeline --download
python -m valuation.prepare_data
python -m research.run                      # writes research/reports/latest.json and latest.md
python -m pytest research backend/tests -q
```

**macOS:** XGBoost needs OpenMP. Run `brew install libomp`, or point it at scikit-learn's bundled copy:
`export DYLD_LIBRARY_PATH=$PWD/.venv/lib/python3.12/site-packages/sklearn/.dylibs`.

If the download fails with a certificate error, run `export SSL_CERT_FILE=$(python -m certifi)` first.

## Current findings

From `reports/latest.md`. That's 10,305 walk-forward test predictions for 4,384 players, in the Premier League, La Liga, Serie A, Bundesliga, Ligue 1 and Eredivisie, over the test seasons 2020/21–2023/24:

| ID | Question | Verdict |
| --- | --- | --- |
| H1 | Previous valuation vs performance statistics alone | **Real**: previous value is €5.15m more accurate per prediction |
| H2 | XGBoost with previous value and trends vs previous value alone | **Rejected**: €38k worse, baseline better in 3/4 seasons |
| H3 | XGBoost vs Random Forest | **Real**: XGBoost €72k more accurate, 4/4 seasons |
| H4 | One model per position | **Rejected**: €43k worse, baseline better in 4/4 seasons |
| H5 | Does age help? | **Real**: €99k more accurate with age, 4/4 seasons |
| R1 | Similar-player forecasts vs value unchanged | **Real**: €342k more accurate, 4/4 seasons |
| R2 | Recommended players vs price peers | **Lucky**: €178k more value gained on average, but the interval crosses zero and they won 2/4 seasons |

Most accurate approach: the previous-valuation baseline (MAE €1.63m in test seasons, €1.85m in the final season).

## How it decides

- **Walk-forward:** for each test season, models train only on earlier seasons whose target value was observed by that season's cutoff. 2024/25 is a final season, reported for confirmation and never used for any choice or verdict.
- **Per hypothesis:** MAE and RMSE for both sides; a 95% interval for the improvement (bootstrap over players); seasons won; a paired permutation p-value (randomly swapping the two models' errors per player); Holm adjustment across every hypothesis in the report; and a shuffled-target chance baseline for context.
- **Verdict:** **real** if adjusted p < 0.05, the interval excludes zero and the challenger wins at least two thirds of test seasons. **Lucky** if it looks better but fails any of these. **Rejected** if the same three checks pass in reverse: the Holm-adjusted reverse p-value (`p_value_reverse`, "is the baseline better?") is below 0.05, the interval is entirely below zero, and the baseline wins at least two thirds of test seasons. The explanation ends with a takeaway, for example "adding minutes played to the previous valuation made predictions worse; keep the previous valuation". **Inconclusive** otherwise. External results have no reverse test, so they can't be rejected.
- **Batches:** several hypotheses can be tested together (`run_batch`, at most 6). They join one Holm correction with everything else in the report. A configuration already in the report under another id is not rerun; its result is returned with `duplicate_of`.
- **Combinations (`combine.py`):**
  - Parents are "real", challenger-better hypotheses with a learning-model challenger, up to three, ranked by walk-forward MAE.
  - Their features are merged, and the merged model is tested against the best parent's own challenger, so "real" means it beats its strongest parent.
  - When no combination is worthwhile, the reason is given instead.
- **Consistency (`consistency.py`):** the report's `consistency` section checks that every model hypothesis:
  - uses the standard test seasons;
  - is the only test of its configuration;
  - has an outcome that matches its MAEs;
  - reports identical errors for experiments it shares with other hypotheses;
  - comes from one data snapshot (`data_fingerprint`);
  - is adjusted in one Holm family with all the others.

## Adding a hypothesis

`POST /research/run` (or `research.run.run_submitted`) with:

```json
{
  "id": "A1",
  "question": "Do goals and assists add to the previous value?",
  "baseline": {"model": "previous_value"},
  "challenger": {"model": "xgboost", "features": ["previous_value", "goals", "assists"]},
  "submitted_by": "assistant"
}
```

Each side is an experiment config: `model` (`median`, `previous_value`, `random_forest`, `xgboost`), `features` (see `research/config.py`; `previous_value` is shorthand), optional `hyperparameters`, `position_specific`, `train_seasons` (`"all"`, a number of recent seasons, or a list) and `test_seasons` (at least three of the walk-forward seasons). Invalid configs are rejected with a reason. Adding a hypothesis re-applies Holm to the whole report, so earlier verdicts can change.

## API

| Endpoint | Returns |
| --- | --- |
| `GET /research/allowed` | Allowed models, features, aliases, typed hyperparameter bounds, defaults and seasons from `config.py` |
| `GET /research/hypotheses` | Built-in and submitted hypotheses |
| `GET /research/experiments` | Every experiment's config, results, breakdowns and feature importance |
| `GET /research/report` | The report; verdicts under `results` (404 before the first run) |
| `POST /research/run` | Runs one hypothesis and returns its result (422 if invalid) |
| `POST /research/run-batch` | `{"hypotheses": [...]}` (at most 6): runs them together under one Holm correction; duplicates return `duplicate_of` |
| `POST /research/combine` | Merges the best real hypotheses and tests the result: `{"parents", "reason", "result", "beats_best_parent"}` |
| `POST /research/reset` | Archives submitted hypotheses under `research/history/` and resets the active report to built-in hypotheses |

## Files

| File | Role |
| --- | --- |
| `config.py` | Seasons, allowed models, features and hyperparameters, statistics settings |
| `data.py` | Loads validated snapshots with position and league labels |
| `experiments.py` | Config validation, models, walk-forward runs |
| `statistics.py` | Bootstrap interval, permutation test, chance baseline, Holm, verdict rule |
| `hypotheses.py` | H1–H5 and comparisons |
| `analysis.py` | Metrics, error breakdowns, permutation feature importance |
| `report.py`, `run.py` | Report writing and the command-line run |

Limitations are listed at the end of `reports/latest.md`.

## External comparisons (Developer 3 handoff)

Call `research.run.record_external_result(result)` after the valuation report has
been generated. Use `R1-forecast` and `R2-recommendations`. The function validates,
saves the raw evidence in `reports/external/`, and recomputes Holm and verdicts for
**all** current results. Reusing an external ID replaces it; full research reruns
retain external evidence. External results do not enter valuation model selection.

Required shape (numbers below are an illustrative contract, not a finding):

```json
{
  "id": "R1-forecast",
  "question": "Do historical comparables improve forecasts?",
  "metric": "mae",
  "baseline_label": "value unchanged",
  "challenger_label": "historical comparables",
  "improvement_eur": 100,
  "ci_95": [20, 180],
  "p_value": 0.03,
  "p_value_method": "One-sided paired permutation grouped by player, 2000 draws, seed 42",
  "per_season": [
    {"season": "2020/21", "improvement_eur": 100, "observations": 50},
    {"season": "2021/22", "improvement_eur": 100, "observations": 50},
    {"season": "2022/23", "improvement_eur": 100, "observations": 50}
  ]
}
```

For recommendations use `metric: "mean_value_change_eur"`. Positive improvement
always favours the challenger: baseline minus challenger MAE for forecasts,
challenger minus baseline value gain for recommendations. The overall improvement
must be the observation-weighted season mean (EUR 1 rounding tolerance).

At least three unique configured walk-forward seasons are required. The final
season is excluded from this evidence. Bounds must be finite and ordered, p must
be in [0, 1], and observation counts must be positive integers. Supply a **computed**
p-value and its actual method; validation cannot verify statistical provenance.
Caller-supplied adjusted p-values, wins and verdicts are rejected. The engine
computes these. Final-season and shuffled-target evidence are explicitly unavailable
for this external contract; no values are invented or labelled as MAE for gain tests.

The current `recruitment/backtest.py` output is **not ready to submit**: it reports
one season and sets p to 0.01 or 0.5 from the confidence interval. Developer 3 must
replace those placeholders with a statistical test, aggregate at least three test
seasons, and submit the above shape. Consequently the checked-in report contains
H1–H5 only; R1/R2 remain an integration dependency. Recompute external evidence
when the underlying recruitment data changes, before regenerating the combined report.

## Frontend handoff (Developer 4)

`frontend/components/ResearchDetail.tsx` exports a default `ResearchDetail` and
`ResearchResult`, `ResearchReport`, `ResearchBestModel`, `ResearchSeason`, and
`ResearchDetailProps` types. Fetch the whole report (not only `results`) and mount:

```tsx
<ResearchDetail
  result={result}
  bestModel={report.best_model}
  limitations={report.limitations}
/>
```

Optional `loading` and `error` props provide status and error states. Missing evidence
is shown explicitly. The component displays per-season wins, outcome, chance and
final-season evidence, plus accessible breakdown and importance tables. `page.tsx`
and `api.ts` are unchanged; Developer 4 owns mounting and type imports.

## Integration validation

The report was regenerated on the existing enriched dataset; its SHA-256 is saved
in `reports/latest.json`. If Developer 1 changes the data, train and rerun again.
The full Python suite currently has nine pre-existing failures: eight pipeline
fixture failures from missing `player_club_id` (Chunk 1), and the forecast route
ignoring injected players (Chunk 3). No commits should be made until these pass.
The new model artifact, research service and component are awaiting that checkpoint.

`POST /research/run` is synchronous and can take substantial time for learning
models. Shared experiments are reused within a run, but there is no persistent
prediction cache. For the demo, generate H1–H5 before starting the server and show
a pending state while an assistant hypothesis runs.
