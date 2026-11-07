# Pipeline alignment handoff — resumed and completed

Updated 7 November 2026 after the user requested continuation.

## Completed

- Shared pipeline/model/recruitment contracts and chronological training export:
  `e87f11d`.
- Corrected upstream download host, timeout and byte-range validation: `fc217f7`.
- Updated schema, cleaning rules, commands, prediction interface and migration docs.
- Added comments explaining the feature cutoff, historical eligibility and evaluation.
- Real archive downloaded and processed successfully: 917,368 filtered appearances,
  41,632 cleaned recruitment rows and 31,015 training examples.
- All three candidates trained on real records. Selected XGBoost achieved final-test
  MAE EUR 7.80m and WAPE 69.49%. This is substantial error; no accuracy claim is made.
- Final suite: 75 tests and 5 subtests passed, including synthetic raw tables through
  training, recruitment and FastAPI. HTTP tests ran outside the sandbox because its
  event-loop startup stalls inside it. One dependency deprecation warning remains.
- Temporary real data/model and final test fixtures were removed. No production
  model was retained. No changes pushed; no developers contacted.

## Remaining product work

1. Retain real dataset outputs and a version-2 fitted model when preparing deployment.
2. Improve and validate the baseline without repeatedly tuning against the same final
   test window. Historical position/league and lagged valuations need verified timing.
3. Connect the mock frontend to the backend; map request/response fields and position
   labels, handle null statistics, and identify model/fallback values clearly.
4. Integrate evidence-grounded AI reporting if required for the demo.

Use [pipeline-validation.md](pipeline-validation.md) for results and limitations,
[data/SCHEMA.md](../data/SCHEMA.md) for cleaning rules, and
[valuation/README.md](../valuation/README.md) for commands and model inputs.
