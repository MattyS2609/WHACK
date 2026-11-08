# Project plan 5: correct the league scope

**Decision (2026-11-08):** the project covers six domestic leagues: Premier League (GB1), La Liga (ES1), Serie A (IT1), Bundesliga (L1), Ligue 1 (FR1) and Eredivisie (NL1). That's the top five plus the Eredivisie. The Primeira Liga (PO1) is removed, and Serie A is added. The continental and international competitions (CL, EL, USC, FIWC, EURO) stay for cross-competition context.

**Serie A is in the source data.** The downloaded Transfermarkt archive has 5,320 IT1 games for 2012–2025, the same as GB1. ADR 0001 said IT1 was unavailable, which was wrong, so no new download is needed.

**Rules:** test-first; commit at each objective when `python -m pytest -q` passes. Generated outputs are rebuilt with the project's own commands, never edited by hand.

## Objective 1: one definition of the leagues in code

- [x] `data/contracts.py` defines `DOMESTIC_LEAGUES` (the six codes and their names). The pipeline's allowed competitions, `valuation.features.DOMESTIC_COMPETITIONS` and `recruitment.config.LEAGUES` are all derived from it, with no other hard-coded league list.
- [x] Tests confirm that IT1 is included, PO1 is excluded, and all three modules agree.

## Objective 2: rebuild everything on the new leagues

- [x] Run, in order:
  1. `python -m data.data_pipeline` (from the existing download)
  2. `python -m valuation.prepare_data`
  3. `python -m valuation.train_model`
  4. `python -m research.run`
  5. `python -m recruitment.backtest`
- [x] Verify that `pipeline_report.json` lists IT1 and not PO1, that player-seasons and clubs include Serie A, and that no PO1 rows remain in the domestic league columns.

## Objective 3: every document matches

- [x] Brief (overview and §6), a new ADR 0002 that supersedes 0001, `data/SCHEMA.md`, the READMEs, `recruitment/INTEGRATION.md`, and the research report's limitations.
- [x] Earlier `project_plan*.md` files stay as they are, as a record of past decisions.

## Objective 4: end-to-end check

- [x] All tests pass, the frontend builds and lints, and the smoke demo passes.
- [x] The report's consistency checks pass.
- [x] `/clubs` includes Serie A clubs and no Primeira Liga clubs, and shortlists and destinations stay within the six leagues.

## Results

The results are recorded below as each objective completes.

**Objective 1 (done).** `data/contracts.py` now defines `DOMESTIC_LEAGUES` and `CONTEXT_COMPETITIONS`. The pipeline's `ALLOWED_COMPETITIONS`, `valuation.features.DOMESTIC_COMPETITIONS` and `recruitment.config.LEAGUES` all derive from them. `data/tests/test_leagues.py` checks that IT1 is included, PO1 is excluded and all three agree. `pytest`: 266 passed.

**Objective 2 (done).**
- **Pipeline:** 42,062 player-seasons (9.7 seconds from the existing download). `pipeline_report.json` allows GB1, ES1, IT1, L1, FR1 and NL1, plus CL, EL, USC, FIWC and EURO.
- **Domestic leagues in the training rows:** IT1 5,438, GB1 5,410, ES1 5,360, FR1 4,913, L1 4,556, NL1 4,060. There's no PO1.
- **Training bug found and fixed.** `python -m valuation.train_model` with no arguments reads `valuation_training.csv`, which has no previous valuations. Coverage was 0%, so XGBoost "won". Retrained with `--data data/processed/valuation_training_enriched.csv`, as the shipped model always was: coverage is now about 100%, and the previous-valuation baseline is selected (validation MAE €1.63m). The README command is corrected in Objective 3.
- **Research on the new leagues** (10,305 test predictions): the verdicts follow the same pattern as before.
  - H1 is real (the previous valuation is €5.15m more accurate than statistics alone).
  - H3 is real (XGBoost beats Random Forest by €72k).
  - H5 is real (age adds €99k).
  - H2 and H4 are not supported.
  - R1 is real (forecasts €342k more accurate).
  - R2 is lucky (€178k better on average, but the interval crosses zero, and it won 2/4 seasons).
- All six consistency checks pass. The best model's error breakdown now includes IT1.
- The report's limitations are now generated from `DOMESTIC_LEAGUES`; they had said "PO1 … Serie A is not included". Removed one experiment file from the old data that no result uses.
- **Note:** 899 player-seasons still carry a PO1 club league. These are players at Portuguese clubs who appear only through Champions League or Europa League games, which the pipeline keeps for context (as it already did for Belgian and other clubs). They're excluded from recruitment, and they have no domestic league in training.
- `pytest`: 267 passed.

**Objective 3 (done).**
- **Brief.** The overview and §6 now name the top five leagues (including Serie A) plus the Eredivisie. The Primeira Liga is gone.
- **New ADR.** `docs/adr/0002-league-scope.md` records the decision and the corrected fact that IT1 is in the source. ADR 0001 is marked as superseded on league scope.
- **Other documents:**
  - `data/SCHEMA.md` and `valuation/README.md` list the six leagues and point to `data/contracts.py`.
  - The README names the leagues, and its `train_model` commands now pass `--data …/valuation_training_enriched.csv`.
  - `research/README.md` findings are refreshed with the rebuilt numbers.
  - `recruitment/INTEGRATION.md` has the scope and the new R1 and R2 numbers.
- **Check:** a search of the repository finds PO1 only in tests that assert its exclusion, the superseded ADR's history, and this plan.
- `pytest`: 267 passed.

**Objective 4 (done).**
- `pytest`: 267 passed. `next build` and `next lint` both clean. Smoke demo: all routes pass on real data.
- **`/clubs` on real data:** 136 clubs: IT1 25, GB1 25, ES1 23, L1 21, FR1 21, NL1 21. Serie A clubs include AC Milan, AC Monza, ACF Fiorentina and AS Roma. There are no Primeira Liga clubs; Benfica is gone.
- **Shortlists and destinations:** Arsenal FC shortlists for four positions draw only from ES1, FR1, GB1, IT1, L1 and NL1. Destinations (131 clubs) are limited to the same leagues.
- The research report's consistency checks pass.
- **Not changed:** player search (`/players`) still finds any active player in the data, including some now at clubs outside the six leagues (for example, a player now at Newell's Old Boys). Recruitment, which the scope rule applies to, never offers them.
