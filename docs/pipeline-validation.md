# Pipeline validation — 7 November 2026

Final suite: **75 tests passed, plus 5 subtests**. Temporary fixtures and fitted
models from the final run were removed automatically. One FastAPI dependency
deprecation warning remains.

## Working paths

- Corrected archive host responds HTTP 200 and accepts byte ranges. Full archive
  download and extraction of the four required tables succeeded.
- Raw source tables build the cleaned recruitment catalogue and a separate,
  chronologically valid valuation training export without manual renaming.
- Shared four-feature inputs work for training, prediction and recruitment.
- Synthetic integration tests cover the full raw-table → model → recruitment →
  FastAPI response path, including age/budget/club filters and nullable statistics.
- Invalid/truncated download chunks, unavailable future labels and conflicting
  observations are rejected or excluded according to `data/SCHEMA.md`.

## Real archive validation

The real public archive was downloaded, cleaned and used to train all three
candidates in temporary storage. Temporary raw data, CSVs, reports and the fitted
model were removed on completion. The production model placeholder remains empty.

| Measure | Result |
| --- | ---: |
| Filtered appearance rows | 917,368 |
| Cleaned recruitment player-season rows | 41,632 |
| Training-eligible season snapshots | 35,266 |
| Training rows with a future label within 365 days | 31,015 |
| Distinct target dates | 978 |
| Training / validation / test rows | 16,014 / 7,403 / 7,598 |

Training dates: 2013-07-02 through 2020-07-31. Validation: 2020-08-01 through
2022-11-15. Final test: 2022-11-16 through 2026-01-13. These are the dates surviving
our filters and joins, not claims about all upstream coverage.

| Model | Validation MAE (EUR) | Validation WAPE |
| --- | ---: | ---: |
| Median baseline | 7,938,642 | 84.70% |
| Random Forest | 6,750,392 | 72.02% |
| XGBoost (selected) | 6,535,143 | 69.73% |

The selected model's final-test MAE was **EUR 7,804,270**, RMSE EUR 14,979,287 and
WAPE **69.49%**. Player-balanced MAE was EUR 6,646,777. Unseen-player test MAE was
EUR 8,420,378 (2,458 players); seen-player MAE was EUR 6,885,060 (1,493 players).
These errors are substantial. Treat the model as an evaluated baseline, not an
accurate pricing system. Further improvements require a new validation plan;
do not tune repeatedly against this final test window.

Training CSV SHA-256:
`e5d5636857d445998df09cbad75332d89ea0816622321472da85bbe02f449d8e`.
Runtime: pandas 3.1.1, scikit-learn 1.9.1, XGBoost 3.4.1, joblib 1.6.0, NumPy 2.5.4.
The cleaned output contained 37 missing ages, 536 missing club names and 26 missing
specific positions; recruitment excludes rows missing its required fields.
Progressive passing remained null for all rows.

## Remaining work and limitations

- Retain real outputs and train a production artifact when ready to use the API
  with real estimates. This verification run intentionally retained no model/data.
- Assess predictive improvements: verified historical position/league/club data,
  properly lagged valuation history, stronger validation, and uncertainty reporting.
  Current model inputs are only age, minutes, goals and assists.
- Frontend remains mock-based. Connect its API adapter, map position/response names,
  preserve null statistics and clearly label fallback/model estimates.
- Scouting reports are templates; an LLM research/report workflow is not integrated.
- Source snapshot freshness, historical club availability and partial-season totals
  constrain interpretation. The model predicts the next recorded value within a
  year after season end, not a transfer fee or live quote.
- The existing FastAPI TestClient emits a dependency deprecation warning. Tests
  stall inside this environment's sandbox event loop but pass outside it.

Reproduce tests with:

```sh
python -m pytest data/tests valuation/tests recruitment/tests backend/tests -q
```

Use a temporary pytest base directory if generated fixtures must be deleted
immediately; otherwise pytest retains recent temporary runs by design.
