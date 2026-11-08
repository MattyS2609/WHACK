# Project plan 4: new research and recruitment features

Follows [`project_plan3.md`](project_plan3.md). Work happens on `main`, one milestone at a time.

**Rules:**
- Test-first.
- Commit when `python -m pytest -q`, `npx next build` and `npx next lint` all pass.
- Tick a milestone only after it has also been exercised on real data.
- Statistics stay honest. Every tested hypothesis joins the Holm correction, and verdicts follow the existing rule.

## Features requested

1. **Several hypotheses per request.** Asking the assistant proposes and tests a batch of distinct hypotheses, not just one.
2. **Combine good hypotheses.** Hypotheses with a "real" verdict are merged into a stronger candidate, which is then tested like any other.
3. **Consistency across hypotheses.** Every hypothesis uses the same protocol (test seasons, metric, data snapshot). Duplicates aren't re-run, and the report checks that the verdicts agree with each other.
4. **Club recruitment is limited to the project's leagues.** Clubs, shortlisted players and destinations come only from the six domestic leagues in the brief and ADR 0001: GB1, ES1, L1, FR1, NL1 and PO1. Serie A isn't in the data.

## Milestone 1: club recruitment limited to the six domestic leagues

- [x] **1.1 One definition of scope.** `recruitment.config.LEAGUES` comes from `valuation.features.DOMESTIC_COMPETITIONS`, and a club's league is its latest season's league in `data/processed/clubs.csv`.
- [x] **1.2 Club selector.** `GET /clubs` lists only clubs whose latest league is one of the six.
- [x] **1.3 Shortlists.** `recommend_players` only considers players whose current club is in those leagues (for example, a player now at Beşiktaş is excluded).
- [x] **1.4 Destinations.** Only clubs in those leagues are ranked.

**Accept:**
- Tests on fixtures with an out-of-scope club.
- On real data, every club in `/clubs` and every shortlisted player's club belongs to one of the six leagues.
- With no club table available (the sample fixtures), nothing is filtered.

## Milestone 2: several hypotheses per request

- [x] **2.1 Batch runner.** `research.run.run_batch(hypotheses)` validates and runs several hypotheses at once. It saves them, then applies one Holm correction to the whole report.
- [x] **2.2 Batch endpoint.** `POST /research/run-batch` with `{"hypotheses": [...]}` returns the judged results (at most 6 per batch).
- [x] **2.3 Several proposals.** `POST /assistant/hypotheses` takes `count` (default 3) and returns that many distinct proposals. Ollama is asked for a list. Offline, proposals come from a fixed pool of meaningful configurations not yet in the report.
- [x] **2.4 UI.** "Ask the assistant" proposes and tests a batch, then shows each result and a summary.

**Accept:**
- Tests for the batch runner, the endpoint and distinct proposals.
- On real data, a batch of 3 runs in seconds and all of them appear in the report.

## Milestone 3: combine good hypotheses

- [x] **3.1 Combination rule.** `research.combine.propose_combination(results, hypotheses)` takes the "real", challenger-better hypotheses that share a baseline and a learning model. It merges the challenger features of the best two or three and uses the most accurate model among them. It returns nothing if fewer than two qualify, or if the combination has already been tested.
- [x] **3.2 Combination endpoint.** `POST /research/combine` proposes the combination, tests it, and says which hypotheses it came from (`combined_from`).
- [x] **3.3 Assistant flow.** After a batch, the assistant tries a combination, and the UI shows whether it beat its parents.

**Accept:**
- Unit tests on synthetic results.
- On real data, a combination is either tested or explicitly reported as not possible, with the reason.

## Milestone 4: consistency across hypotheses

- [x] **4.1 No duplicate runs.** A submitted hypothesis whose baseline and challenger configuration matches one already in the report is not re-run. The existing result is returned, marked `duplicate_of`.
- [x] **4.2 Shared protocol.** A batch must use the same test seasons and metric. The report records the data snapshot each result used.
- [x] **4.3 Consistency checks.** `research.consistency.check(report)` confirms that:
  - every model result uses the standard test seasons;
  - no configuration appears twice;
  - each outcome agrees with its baseline and challenger walk-forward MAEs;
  - shared experiments have identical errors in every hypothesis that uses them.

  The results go in the report as `consistency`, and are shown in the UI and `latest.md`.
- [x] **4.4 Docs and end-to-end check.** README and INTEGRATION updates, then the full checks and the smoke demo.

**Accept:**
- Unit tests for each check.
- The real report's consistency checks all pass.

## Results

The results are recorded below as each milestone completes.

**Milestone 1 (done).**
- `pytest`: 238 passed, 1 failed. The failure is `test_assistant_hypothesis_does_not_return_an_identical_baseline`, which was already failing after Matthew's heuristic-baseline commit `f771d1e`. It's fixed in Milestone 2.
- **Real data:**
  - `/clubs` lists 133 clubs, all in ES1, FR1, GB1, L1, NL1 and PO1. Beşiktaş is no longer listed.
  - Shortlists for Arsenal FC (central midfield, centre-forward and centre-back) contain only players from those leagues. Kökçü, now at Beşiktaş, is excluded.
  - Destinations for player 592979: 127 clubs, all in those leagues.
- **Rule:** a club's league is its latest season's league in `clubs.csv`. If the club table has no leagues, or describes none of the players' clubs, nothing is filtered. This keeps synthetic pipeline tests and the sample fixtures working.

**Milestone 2 (done).**
- `pytest`: 245 passed, including the assistant test that was already failing; it now checks that a proposal identical to its baseline is replaced. `next build` and `next lint` both clean.
- **Real data, the UI flow with Ollama stopped:** `/assistant/hypotheses` with `count: 3` proposed 3 distinct hypotheses (the requested configuration, then current-season statistics, then performance trends). `/research/run-batch` tested all 3 in 1.8 seconds.
- **Results:** all three were inconclusive. Each was worse than the previous valuation alone: by €47k (won 1/4 seasons), €128k (0/4) and €137k (0/4). That's consistent with H2.
- The report went from 10 to 13 results under one Holm correction. The batch summary template lists every result's verdict.

**Milestone 3 (done).**
- `pytest`: 252 passed. `next build` and `next lint` both clean.
- **Rule:**
  - Parents are "real", challenger-better hypotheses with a learning-model challenger, ranked by walk-forward MAE. Every hypothesis shares the same test seasons, so the MAEs are directly comparable; improvements against different baselines are not.
  - The candidate is the best parent's model, using the union of the parents' features.
  - It's tested against the best parent's own challenger, and joins the Holm correction like any other hypothesis.
- **Real data:** a second assistant batch found one new real result: `assistant-xgboost-b0bcee`, where performance statistics alone beat the median heuristic by €1.69m (4/4 seasons). The other two were inconclusive.
- `/research/combine` then reported, correctly, that no combination was worth testing: "H3, the most accurate parent, already uses every feature of H5, assistant-xgboost-a031e6, so combining them adds no new features." The UI shows that reason, or the combination's verdict when one is tested.

**Milestone 4 (done).**
- `pytest`: 263 passed. `next build` and `next lint` both clean. Smoke demo: all routes pass on real data.
- **Duplicates.** On real data, resubmitting H3's configuration as `again-h3` returned H3's result (`duplicate_of: "H3"`), without running anything or writing to the report. A batch that tests one configuration twice is rejected.
- **Data snapshot.** Every result now records `data_fingerprint`, and the report records it under `data`. API-triggered runs had been overwriting the report's data hash with null.
- **Regenerated report.** Rebuilt with `python -m research.run` (14 seconds). All 16 results reproduce exactly, with identical verdicts and MAEs. The data hash is back (`f28dfb58…`).
- **Consistency checks on the real report** (all six pass):
  - standard test seasons (14 model hypotheses);
  - no duplicate configurations;
  - outcomes match errors;
  - shared experiments agree (14 configurations);
  - same data snapshot;
  - single Holm correction (16 p-values).
- The research page shows the consistency panel, and the batch list marks duplicates. The README, `research/README.md` and `recruitment/INTEGRATION.md` are updated.

**Still to do:** clicking through the UI in a browser; a live Ollama run, since every check used the offline path.
