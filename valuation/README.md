# Player valuation

Predicts the next recorded EUR market value after a season snapshot, using
`age_at_season_start`, `minutes_played`, `goals` and `assists`. The shared names live
in `data/contracts.py`; cleaning and label timing are defined in [data/SCHEMA.md](../data/SCHEMA.md).

## Build data, train and test

From the repository root (Python 3.11+):

```sh
python3 -m venv valuation/.venv
source valuation/.venv/bin/activate
python -m pip install -r requirements.txt
python -m data.data_pipeline --download
python -m valuation.train_model
python -m pytest data/tests valuation/tests recruitment/tests backend/tests -q
```

The pipeline creates two distinct inputs:

- Recruitment reads `data/cleaned_players.csv`.
- Training reads `data/processed/valuation_training.csv` by default.

For other locations use:

```sh
python -m valuation.train_model --data /path/to/valuation_training.csv --model /path/to/model.joblib --report /path/to/evaluation.json
```

Training writes `valuation/saved_model.joblib` and
`valuation/saved_model.evaluation.json` by default, replacing existing output files.
Training and serving must use compatible dependencies. `requirements-lock.txt`
records the earlier tested valuation environment, not the entire backend environment.

## Training contract

Required columns are `player_id`, all four model features, `feature_cutoff_date`,
`valuation_date`, `next_market_value_in_eur`, and `currency` (`EUR`). `season` is
retained by the pipeline for traceability. Targets must be finite and non-negative;
feature values can be missing, but invalid or negative values are rejected by training.
Each player/valuation-date pair must be unique. Cutoff must strictly precede target.

The pipeline selects the first recorded value strictly after June 30, at most 365
days later, and excludes snapshots without a suitable label. Full-season statistics
are therefore never paired with a target from earlier in that season. Current
profile fields are excluded from the model because they are not reliable historical
snapshots. Do not substitute current or highest valuation for missing labels.

## Evaluation and exported model

1. Split distinct target dates approximately 60/20/20 into training, validation and
   final test. At least three dates are required; whole dates stay together.
2. Fit numerical median imputation on training rows only. Entirely missing columns
   use the imputer's zero fallback; this is a modelling fallback, not a measured fact.
3. Fit median baseline, Random Forest and XGBoost with fixed seed 42.
4. Select the lowest validation MAE, then evaluate that fitted model on the final
   test. Export that exact training-only fit; do not silently refit on test rows.
5. Report EUR MAE/RMSE, WAPE (null for zero total targets), player-balanced MAE,
   date ranges, player overlap, seen/unseen-player test performance, source hash,
   missingness and library versions. Negative estimates are clipped to zero in
   both evaluation and serving.

Repeated-player observations are correlated. These are descriptive metrics, not
independent-sample confidence intervals. Do not repeatedly tune against the final
test window. No candidate is presumed accurate; the baseline can win.

## Prediction interface

```python
from valuation import predict_player_value

result = predict_player_value({
    "age_at_season_start": 22,
    "minutes_played": 2100,
    "goals": 4,
    "assists": None,
})
```

Returns `predicted_value` (actual numeric estimate), `currency` (`EUR`) and `model`
(selected name). Every feature key is required; unknown values can be `None`.
Extra fields are ignored, including any target values. A complete cleaned player
row can be passed directly; recruitment passes the same four canonical fields.

For older callers, `age` aliases `age_at_season_start` during prediction only; it
must mean age on July 1 of the feature season. Conflicting aliases raise an error.
Training CSVs require the canonical name. Club/league/position are no longer model
features. Artifact schema is **version 2**; version 1 artifacts must be retrained.

`VALUATION_MODEL_PATH` selects a trusted alternate artifact. Missing/empty model
files raise `FileNotFoundError`; malformed inputs or incompatible models raise
`ValueError`. Loaded models are cached by path, modification time and file size.
Joblib files must come from a trusted source.

## Validation and remaining integration

Synthetic tests train actual candidates in temporary directories and check date
splits, source cleaning, export/import, input consistency, missing values, eligibility,
recruitment and HTTP responses. Synthetic accuracy is not real-world accuracy.
See [pipeline validation](../docs/pipeline-validation.md) for the latest check results.

The frontend still uses mock data and does not call these endpoints. Before a real
demo, build the real dataset, retain a trained version-2 artifact, inspect its report,
restart the API to reload cleaned data, and connect the frontend to the backend.
