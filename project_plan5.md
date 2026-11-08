# Project plan 5: correct the league scope

**Decision (2026-11-08):** the project covers six domestic leagues: Premier League (GB1), La Liga (ES1), Serie A (IT1), Bundesliga (L1), Ligue 1 (FR1) and Eredivisie (NL1). That's the top five plus the Eredivisie. The Primeira Liga (PO1) is removed, and Serie A is added. The continental and international competitions (CL, EL, USC, FIWC, EURO) stay for cross-competition context.

**Serie A is in the source data.** The downloaded Transfermarkt archive has 5,320 IT1 games for 2012–2025, the same as GB1. ADR 0001 said IT1 was unavailable, which was wrong, so no new download is needed.

**Rules:** test-first; commit at each objective when `python -m pytest -q` passes. Generated outputs are rebuilt with the project's own commands, never edited by hand.

## Objective 1: one definition of the leagues in code

- [x] `data/contracts.py` defines `DOMESTIC_LEAGUES` (the six codes and their names). The pipeline's allowed competitions, `valuation.features.DOMESTIC_COMPETITIONS` and `recruitment.config.LEAGUES` are all derived from it, with no other hard-coded league list.
- [x] Tests confirm that IT1 is included, PO1 is excluded, and all three modules agree.

## Objective 2: rebuild everything on the new leagues

- [ ] Run, in order:
  1. `python -m data.data_pipeline` (from the existing download)
  2. `python -m valuation.prepare_data`
  3. `python -m valuation.train_model`
  4. `python -m research.run`
  5. `python -m recruitment.backtest`
- [ ] Verify that `pipeline_report.json` lists IT1 and not PO1, that player-seasons and clubs include Serie A, and that no PO1 rows remain in the domestic league columns.

## Objective 3: every document matches

- [ ] Brief (overview and §6), a new ADR 0002 that supersedes 0001, `data/SCHEMA.md`, the READMEs, `recruitment/INTEGRATION.md`, and the research report's limitations.
- [ ] Earlier `project_plan*.md` files stay as they are, as a record of past decisions.

## Objective 4: end-to-end check

- [ ] All tests pass, the frontend builds and lints, and the smoke demo passes.
- [ ] The report's consistency checks pass.
- [ ] `/clubs` includes Serie A clubs and no Primeira Liga clubs, and shortlists and destinations stay within the six leagues.

## Results

The results are recorded below as each objective completes.

**Objective 1 (done).** `data/contracts.py` now defines `DOMESTIC_LEAGUES` and `CONTEXT_COMPETITIONS`. The pipeline's `ALLOWED_COMPETITIONS`, `valuation.features.DOMESTIC_COMPETITIONS` and `recruitment.config.LEAGUES` all derive from them. `data/tests/test_leagues.py` checks that IT1 is included, PO1 is excluded and all three agree. `pytest`: 266 passed.
