# Research engine (Developer 2)

Tests hypotheses about player valuation on seasons the models never saw, and labels each result **real**, **lucky** or **inconclusive**.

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

From `reports/latest.md` (31,015 snapshots; test seasons 2020/21–2023/24):

| ID | Question | Verdict |
| --- | --- | --- |
| H1 | Previous valuation vs performance statistics alone | **Real**: previous value is €5.55m more accurate per prediction |
| H2 | XGBoost with previous value and trends vs previous value alone | **Not supported**: €35k worse, won 1/4 seasons |
| H3 | XGBoost vs Random Forest | **Real**: XGBoost €60k more accurate, 4/4 seasons |
| H4 | One model per position | **Not supported**: €38k worse, 0/4 seasons |
| H5 | Does age help? | **Real**: €97k more accurate with age, 4/4 seasons |

Most accurate approach: the previous-valuation baseline (MAE €1.54m in test seasons, €1.73m in the final season).

## How it decides

- **Walk-forward:** for each test season, models train only on earlier seasons whose target value was observed by that season's cutoff. 2024/25 is a final season, reported for confirmation and never used for any choice or verdict.
- **Per hypothesis:** MAE and RMSE for both sides; a 95% interval for the improvement (bootstrap over players); seasons won; a paired permutation p-value (randomly swapping the two models' errors per player); Holm adjustment across every hypothesis in the report; and a shuffled-target chance baseline for context.
- **Verdict:** **real** if adjusted p < 0.05, the interval excludes zero and the challenger wins at least two thirds of test seasons. **Lucky** if it looks better but fails any of these. **Inconclusive** otherwise; `outcome` says whether the baseline was clearly better.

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
| `GET /research/hypotheses` | Built-in and submitted hypotheses |
| `GET /research/experiments` | Every experiment's config, results, breakdowns and feature importance |
| `GET /research/report` | The report; verdicts under `results` (404 before the first run) |
| `POST /research/run` | Runs one hypothesis and returns its result (422 if invalid) |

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
