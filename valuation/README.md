# Developer 2: player valuation

Independent implementation of historical EUR market-value prediction. No other
workstream is modified or contacted. The data contract below is an explicit local
assumption. No real data is available yet: the repository CSV and model file are
empty placeholders. No real model performance has been measured.

## Run

From the repository root (Python 3.11 or newer):

```sh
python3 -m venv valuation/.venv
source valuation/.venv/bin/activate
python -m pip install -r valuation/requirements.txt
python -m unittest discover -s valuation/tests -v
python -m valuation.train_model --data data/cleaned_players.csv
```

Training writes `valuation/saved_model.joblib` and
`valuation/saved_model.evaluation.json`. Override with `--model` and `--report`.
Existing output files are replaced. Input, model and report paths must differ.
The report is JSON with source hash, library versions, missingness, date ranges,
player overlap, model comparisons and final evaluation. Do not repeatedly tune
against the final test results.

## CSV contract

Required columns:

| Columns | Meaning |
| --- | --- |
| `player_id` | Stable, non-empty identifier; never a feature |
| `valuation_date` | Target observation date, parsed in UTC |
| `feature_cutoff_date` | Latest date contributing to any feature, strictly before the target date |
| `market_value` | Finite, non-negative EUR target; never a feature |
| `currency` | Must be `EUR` on every row |
| `age`, `minutes_played`, `goals`, `assists` | Numeric features; missing allowed, negative/infinite rejected |
| `position`, `league`, `club` | Categorical features; missing allowed |

Dates are normalized to days. Every player/date must be unique. Invalid rows fail
validation rather than being silently dropped. Extra columns are ignored. Source
provenance cannot be proven from a cutoff column: all statistics must actually
predate the target. Use historical age and club, and never full-season totals for
a target earlier in that season. Do not invent absent statistics or cutoff dates.
Passing, defensive and lagged valuation features are deferred until trustworthy
historical columns exist. Transfer fees are never the target.

## Training and evaluation

- Split distinct dates approximately 60/20/20 into training, validation and final
  test; at least three dates are required and each window retains whole dates.
- Fit median numeric imputation, constant categorical imputation and one-hot
  encoding only on training rows. Unseen categories are accepted.
- Compare median baseline, Random Forest and XGBoost with fixed seed 42.
- Select by validation MAE. Export the same training-only fit evaluated on the
  final test, without refitting on validation or test rows.
- Report MAE and RMSE in EUR and WAPE in percent. WAPE is null if all targets are
  zero. Also report mean per-player MAE to reduce dominance by frequent players,
  player overlap, and final-test metrics for seen and unseen players separately.
- Repeated observations remain correlated. These are descriptive metrics, not
  independent-sample confidence intervals. Small windows may be unstable. The
  baseline can win; no model is assumed accurate in advance.
- Clip negative predictions to zero both in evaluation and serving.

## Prediction interface

```python
from valuation import predict_player_value

result = predict_player_value({
    "age": 22, "minutes_played": 2100, "goals": 4, "assists": None,
    "position": "Midfielder", "league": "Example League", "club": "Example FC",
})
```

Returns `predicted_value` (numeric), `currency` (`EUR`) and `model` (selected name).
Every feature key is required; unknown values may be `None`. Extra keys, including
market value, do not reach the model. Missing or empty artifacts raise
`FileNotFoundError`; invalid inputs/artifacts raise `ValueError`.
`VALUATION_MODEL_PATH` selects another artifact. Trusted artifacts are cached and
reloaded when their modification time or size changes. Never load untrusted
joblib files. Artifact schema version 1 includes pipeline, features, currency,
model name and report metadata. Keep training and serving dependencies identical.

## Verification and remaining work

Tests use explicitly synthetic data and temporary directories, and cover actual
training of all candidates, prediction round trips, target exclusion, unseen
categories, missing values, temporal splitting, validation, and player weighting.
They never populate the production model or report with synthetic results.

Dependencies are now installed and all eight tests pass, including real fitting
of all three candidates, CLI export and prediction round trips. The seeded random
fixture contains 600 clearly marked testing observations; generated CSVs, models
and JSON reports live in temporary directories and are automatically removed.
See `reports/synthetic-testing.md` for results and limits. The all-missing
categorical case uncovered a dtype bug which is now fixed and regression-tested.

`requirements-lock.txt` records the tested Python 3.14 Linux environment. Use
`python -m pip install -r valuation/requirements-lock.txt` to reproduce these
versions on a compatible platform; `requirements.txt` retains broader ranges.

Next: supply a real CSV satisfying this documented contract, run the training
command, inspect the generated evaluation, and exercise the
public function on a real historical example. This requires no contact with other
developers.

API references consulted: [scikit-learn OneHotEncoder](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.OneHotEncoder.html)
and [XGBoost Python API](https://xgboost.readthedocs.io/en/stable/python/python_api.html).
