# Developer 2 improvements — 7 November 2026

## Implemented

- Historical feature preparation under `valuation/`, preserving existing pipeline
  inputs and writing separate enriched training and serving CSVs.
- Prior valuation/date and freshness; immediately prior-season statistics; signed
  changes in minutes, goals and assists; historical domestic competition identity.
- Previous-value baseline with a training-only median fallback for unknown prices.
- Six candidates including original models, regularized absolute-error XGBoost and
  log-target XGBoost. Selection remains validation MAE, never final-test performance.
- Optional horizon filtering (1–365 days) and error breakdowns by price, age, year,
  season, horizon and competition; coverage and test baseline comparisons.
- Optional descriptive validation-error band, explicitly not a calibrated interval.
- Version-3 artifacts and the unchanged three-key prediction response. Two small
  recruitment adapter changes forward optional features and select an enriched CSV.

Current profile position and league are not used as historical evidence. Competition
identity is learned context, not an objective rating of league difficulty. Nationality
was not added. Both categorical and numerical preprocessing fit only training data.

## Verification

83 tests passed plus 5 subtests across `data/tests`, `valuation/tests`,
`recruitment/tests` and `backend/tests`. These include actual fitting/export/loading,
future-price rejection, prior-season gaps, signed changes, unknown competition,
horizon filtering, previous-baseline selection, and enriched recruitment predictions.
The original HTTP path also passes. Temporary integration-test fixtures were removed.
The FastAPI dependency emits one existing TestClient deprecation warning.

## Real-data experiment

Downloaded the same public archive into temporary storage, rebuilt the original
pipeline outputs, enriched them, and evaluated the six predefined candidates once.
No settings were changed after observing these final-test results. Temporary source
files, derived CSVs and fitted model were removed; no production artifact was saved.
The full JSON report is [enriched-evaluation.json](enriched-evaluation.json).

There were 31,015 examples: 16,014 training, 7,403 validation and 7,598 final-test rows.
Date splits match the earlier four-feature experiment. Training prior-price coverage
was 99.9875%; validation and test coverage were 100%.

| Candidate | Validation MAE (EUR) | Validation WAPE |
| --- | ---: | ---: |
| Median baseline | 7,938,642 | 84.70% |
| **Previous-value baseline (selected)** | **1,378,550** | **14.71%** |
| Random Forest | 1,559,270 | 16.64% |
| XGBoost | 1,481,978 | 15.81% |
| Regularized XGBoost | 1,468,832 | 15.67% |
| Log-target XGBoost | 1,420,875 | 15.16% |

The selected baseline's final-test MAE was **EUR 1,667,281**, RMSE EUR 3,379,615 and
WAPE **14.85%**. Unseen-player test MAE was EUR 1,774,033. The previous four-feature
model had MAE EUR 7,804,270 and WAPE 69.49% on the same date split.

This means previous prices are a strong forecasting baseline, and none of the
learning candidates beat that baseline on validation. It does NOT demonstrate that
ML now makes independent accurate valuations. The winning model simply carries
forward the last known price. As a result, it cannot independently identify
undervaluation relative to that same price.

The validation-error-band radius was EUR 4m. That global, validation-selected error
summary is not a guaranteed 90% interval for an individual player. Price and horizon
slices vary; 7,045 of the 7,598 final-test examples have a 91–180-day horizon, so this
run should not be presented as a short-term forecasting benchmark.

This reuses a historical evaluation period already inspected during development;
it is a diagnostic comparison, not a newly untouched prospective test. Future
iterations should use rolling chronological validation and reserve a fresh final
period. Do not change the declared horizon after seeing test scores to improve a
headline number.

## Reproduction

```sh
python -m data.data_pipeline --download
python -m valuation.prepare_data
python -m valuation.train_model --data data/processed/valuation_training_enriched.csv
RECRUITMENT_PLAYERS_CSV=data/processed/valuation_players.csv uvicorn backend.main:app --reload
```

See `valuation/README.md` for CLI overrides, feature meanings and artifact migration.
The JSON stores the original temporary source path for provenance; it no longer
exists. Reproduction regenerates the CSV, and its SHA-256 should be checked against
the report when comparing runs on the same snapshot.
