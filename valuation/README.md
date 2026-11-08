# Player valuation (Developer 2)

Predict the next recorded EUR market value after a season snapshot. The enhanced
model uses historical prices, prior-season performance and domestic competition
identity as well as the original four numerical inputs. It never treats current
profile club, position, nationality or maximum value as historical evidence.

## Run the enhanced pipeline

From the repository root (Python 3.11+):

```sh
source valuation/.venv/bin/activate
python -m pip install -r requirements.txt
python -m data.data_pipeline --download
python -m valuation.prepare_data
python -m valuation.train_model --data data/processed/valuation_training_enriched.csv
python -m pytest data/tests valuation/tests recruitment/tests backend/tests -q
```

`prepare_data` reads the existing outputs; it does not change Developer 1's cleaning
rules or overwrite its CSVs. It writes:

- `data/processed/valuation_players.csv`: enriched snapshots for prediction/recruitment.
- `data/processed/valuation_training_enriched.csv`: the same features joined to the
  exact historical rows in the original training export.

The preparation CLI also accepts `--cleaned`, `--appearances`, `--training`,
`--players-output` and `--output`. All input/output paths must differ.

To make recruitment use the enriched inputs, restart the backend with:

```sh
RECRUITMENT_PLAYERS_CSV=data/processed/valuation_players.csv uvicorn backend.main:app --reload
```

An explicitly supplied missing recruitment CSV fails visibly instead of falling
back to mock data. Without that environment variable the existing cleaned CSV
behaviour is preserved, but the new historical context will be absent.

Training still defaults to the original four-feature CSV if `--data` is omitted,
for backwards compatibility. Missing optional history is imputed; that is not
an equivalent substitute for preparing the enriched data.

## Features and provenance

| Column | Source / meaning |
| --- | --- |
| `age_at_season_start` | Whole years on July 1; original required input |
| `minutes_played`, `goals`, `assists` | Filtered season totals; original required inputs |
| `previous_market_value_in_eur` | Existing `historical_market_value_in_eur`, observed on/before cutoff |
| `previous_valuation_date` | Provenance date; required when a previous value is present, not a model feature |
| `previous_valuation_age_days` | Recomputed from cutoff minus previous date; freshness of the price |
| `previous_season_minutes_played`, `previous_season_goals`, `previous_season_assists` | Immediately preceding season, for the same player |
| `minutes_change`, `goals_change`, `assists_change` | Current season minus previous season; negative changes allowed |
| `historical_domestic_competition_id` | Domestic competition with most observed minutes in that historical season |

Domestic competition selection uses the project's six leagues (`GB1`, `ES1`,
`IT1`, `L1`, `FR1`, `NL1`; `data.contracts.DOMESTIC_LEAGUES`). European/international games are excluded from
this choice. Ties are broken by competition ID. A player appearing in multiple
leagues is represented by the main one, not a weighted league-strength rating.
Missing league or prior season remains unknown. Gaps are not treated as adjacent
years. No historical position feature is fabricated from the current profile.

Base names remain in `data/contracts.py`; optional feature definitions live in
`valuation/features.py`. To add another feature, update preparation, validation,
preprocessing and train/serve tests together. Extra future-target fields are ignored.

## Training, tuning and evaluation

Targets are `next_market_value_in_eur`, dated strictly after `feature_cutoff_date`.
By default the existing 365-day label window is retained. To restrict experiments:

```sh
python -m valuation.train_model --data data/processed/valuation_training_enriched.csv --max-horizon-days 90 --model /tmp/experiment.joblib --report /tmp/experiment.json
```

This filters to labels observed within 90 days; it is not an exact 90-day target.
Actual future `prediction_horizon_days` is derived only for cohort filtering and
error reporting, never as a model input. Restricting the horizon changes the cohort
and potentially the chronological splits: metrics are not directly comparable
unless the evaluation rows are matched.

Six predeclared candidates are compared on validation MAE:

1. Median baseline.
2. Previous-value baseline (unchanged prior price; training-target median if absent).
3. Random Forest.
4. Original XGBoost settings.
5. Regularized XGBoost using absolute-error loss.
6. XGBoost predicting `log1p(value)`, inverted back to EUR for every evaluation.

Numerical median imputation and categorical one-hot encoding are fitted on training
rows only. Unseen competitions are accepted. All-missing numerical columns use the
imputer's zero fallback, a modelling choice rather than an invented measured value.

Distinct target dates split approximately 60/20/20; whole dates stay together.
The best validation model is evaluated once on final test and exported without
refitting. The previous-value baseline can win and supports normal prediction.
Candidate settings live in `train_model.build_candidates()`; change one experiment
at a time and use chronological validation, not repeated final-test tuning.

The JSON report includes MAE, RMSE, WAPE, player-balanced MAE, seen/unseen-player
results, prior-value coverage and error breakdowns by price band, age band, target
year, feature season, horizon and historical competition. It also evaluates the
previous-value baseline on the same test rows. Slice metrics are descriptive;
small groups should not drive strong claims. Repeated player rows are correlated.

## Prediction and compatibility

```python
from valuation import predict_player_value

result = predict_player_value({
    "age_at_season_start": 22, "minutes_played": 2100, "goals": 4, "assists": 5,
    "previous_market_value_in_eur": 10000000,
    "previous_valuation_date": "2024-06-01",
    "feature_cutoff_date": "2024-06-30",
    "historical_domestic_competition_id": "GB1",
})
```

These are illustrative inputs, not real player observations. The result retains
exactly `predicted_value`, `currency`, `model`. Four-feature callers still work;
missing optional features are imputed. `age` remains a prediction-time alias for
season-start age. To benefit from trends, pass a complete enriched player row.

The recruitment adapter forwards optional history and date metadata when present.
Predictions with prior values require both dates and reject any prior date after
the cutoff. This checks timestamp consistency; it cannot independently verify the
truth of caller-provided provenance.

`predict_player_value_with_error_band()` in `prediction.py` additionally returns
`historical_error_band`. Its radius is the 90th-percentile absolute validation
error for the selected model. **It is a descriptive error band, not a calibrated
90% prediction interval or confidence guarantee.** Validation also selected the
model, and temporal/player dependence limits coverage claims.

Artifacts now use **schema version 3**. Retrain old versions; model features and
preprocessing changed. `VALUATION_MODEL_PATH` selects an alternate trusted model.
Missing models raise `FileNotFoundError`; malformed inputs/models raise `ValueError`.
Joblib artifacts must be trusted and served with compatible dependency versions.

## Validation and limits

See [improvement results](reports/improvements.md) for tests and the real-data
experiment. Generated datasets and models are not committed. The earlier
four-feature evaluation is retained in `docs/pipeline-validation.md` as a historical
baseline. Improvements in aggregate error do not establish unbiased valuations or
accurate estimates for every player. Frontend integration remains separate work.

## Shipped demo artifact

`saved_model.joblib` is a trusted, repository-generated artifact trained on
`data/processed/valuation_training_enriched.csv`; reproduce it with the enhanced
training command above. `saved_model.evaluation.json` records source SHA-256,
dependency versions, chronological splits, validation selection and held-out error.
The selected model is `PreviousValueBaseline`. The artifact test exercises
`predict_player_value_with_error_band` and requires a positive value and a valid
historical error band. The band is descriptive, not guaranteed individual coverage.
Keep the recorded dependency versions compatible when loading the artifact.
