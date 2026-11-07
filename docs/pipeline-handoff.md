# Pipeline alignment handoff

Paused at the user's request on 2026-11-07. Resume only when requested.

## Completed checkpoint

Commit `e87f11d` on local `main`: Align pipeline and valuation contracts with historical training export.

- Shared attribute names in `data/contracts.py`.
- Existing cleaned player-season output retained for recruitment.
- New `data/processed/valuation_training.csv` pairs season-end features with the first observed valuation strictly afterwards, within 365 days.
- Training eligibility uses appearances accumulated by the feature cutoff; future appearances cannot qualify earlier snapshots.
- Model features are `age_at_season_start`, `minutes_played`, `goals`, `assists`. Current profile club, league and position are excluded from historical training.
- Model artifact schema is now version 2. Old fitted artifacts need retraining.
- Recruitment passes canonical feature names; prediction still accepts `age` as an alias when unambiguous.
- Fixed round-of-16 filtering, optional card-column handling, missing-stat preservation, duplicate appearance handling, birthday-aware age, download range termination and missing-stat recruitment responses.
- Root requirements compose the component dependencies.
- Added synthetic pipeline-to-training-to-recruitment-to-HTTP integration tests.

Validation: 70 tests passed, plus 5 subtests, using:

```sh
PYTHONDONTWRITEBYTECODE=1 timeout 60 valuation/.venv/bin/python -B -m pytest data/tests valuation/tests recruitment/tests backend/tests -q -p no:cacheprovider -o faulthandler_timeout=20
```

The HTTP TestClient stalled inside the sandbox; the same suite passed outside it after approval. One dependency deprecation warning recommends httpx2. No production model was trained. No changes have been pushed. The user requested regular commits; continue committing tested checkpoints.

## Next work, not completed

1. Fix the existing archive hostname typo in `data/data_pipeline.py`: it currently contains `pub-e682421888d945d684bcae889b0ec20`, but the upstream README links to `pub-e682421888d945d684bcae8890b0ec20` (missing `0` in local code). The range-loop fix is tested with mocked downloads; real downloading has not been verified.
2. Rewrite `data/SCHEMA.md` and `valuation/README.md`, and update root README plus recruitment integration documentation. They still describe the old training columns, categorical features, schema version and command. Default training now reads `data/processed/valuation_training.csv`, NOT `data/cleaned_players.csv`.
3. Document the competition allowlist, international knockout-only rule, 20-appearance eligibility, missing-value and duplicate policies, three separate valuation meanings, timing rules and limitations. Make the generated `pipeline_report.json` discoverable.
4. Document that the upstream snapshot is paused and current to 6 July 2026; player valuations end 12 June 2026. Latest seasons may therefore have no subsequent training labels. Current club/profile data are not historical snapshots. Predictions estimate the next recorded value after season features, not a live quote.
5. Update stale recruitment notes that say the model requires league/club/position and that schema alignment is pending. Keep public response fields stable and explain null statistics. The frontend remains mock-based; connecting it has not been done.
6. Review edge cases and add any necessary regression checks, rerun relevant tests, then commit the next checkpoint. Review temporary pytest outputs from the interrupted/successful runs and remove only task-generated test artifacts if appropriate.

## Sources inspected

- https://github.com/dcaribou/transfermarkt-datasets
- https://raw.githubusercontent.com/dcaribou/transfermarkt-datasets/master/README.md
- https://raw.githubusercontent.com/dcaribou/transfermarkt-datasets/master/dbt/models/curated/players.sql
- https://raw.githubusercontent.com/dcaribou/transfermarkt-datasets/master/dbt/models/curated/appearances.sql
- https://raw.githubusercontent.com/dcaribou/transfermarkt-datasets/master/dbt/models/curated/player_valuations.sql

The upstream player table exposes current profile/current and maximum values; appearances expose per-game statistics; historical valuation records supply dated values. No external developers were contacted.
