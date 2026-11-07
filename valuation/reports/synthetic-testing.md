# Synthetic testing only — not real valuation accuracy

Historical checkpoint: these numbers describe the earlier feature configuration.
For the current version-2 pipeline and real-data evaluation, see
[the current validation report](../../docs/pipeline-validation.md).

Verified on 2026-11-07. Eight tests passed using the versions recorded in
`valuation/requirements-lock.txt`. No real player observations were used.

The seeded random generator (`valuation/tests/synthetic_data.py`, seed 42)
creates 600 rows across ten dates with an intentionally learnable relationship
between attributes and target, plus random noise. Every row carries
`testing_data_only=True`; identifiers, clubs and league are labelled as test data.
The CSV, fitted model and generated JSON report are temporary and automatically
removed. The production CSV and model placeholders remain untouched.

Split: 360 training rows, 120 validation rows, 120 final-test rows. Later test
observations include both previously seen and unseen player IDs.

| Candidate | Validation MAE (synthetic EUR) | Validation WAPE |
| --- | ---: | ---: |
| Median baseline | 3,377,565 | 33.25% |
| Random Forest | 432,505 | 4.26% |
| XGBoost | 305,358 | 3.01% |

XGBoost was selected on validation MAE. On the held-out synthetic test window:
MAE 364,783, RMSE 458,096, WAPE 3.74%. Both learning models beat baseline MAE by
more than 50%, satisfying the explicit learning check. This demonstrates that the
pipeline learns this artificial relationship, not that it values footballers well.

Coverage includes training all candidates, CLI output, artifact/report round trips,
prediction parity on all 120 held-out rows, target exclusion, unseen categories,
missing values, all-missing features, zero targets, chronological date separation,
training-only imputer fitting, repeated-player metrics, invalid inputs, duplicate
observations, insufficient dates, path collisions and missing artifacts.

First run found a real bug: all-missing categorical columns were inferred as
numeric and failed string imputation. Explicit object dtype fixed it. A separate
fixture assignment needed object dtype to inject infinity under current pandas.
All eight tests passed after both fixes. This coverage cannot guarantee every
possible future input or library version will work.

Reproduce from the repository root:

```sh
valuation/.venv/bin/python -m unittest discover -s valuation/tests -v
```
