# Project plan 7: club recruitment tab

**Scope:** only the club recruitment tab. That's the `Recruitment` component in `frontend/app/page.tsx`, the recruitment functions in `frontend/lib/api.ts`, a new `frontend/lib/recruitment.ts`, and `backend/routes/recruitment.py`. **No other tab is touched:** player valuation, custom analysis and AI research stay as they are, and so do the shared `toPlayer` and `request` helpers.

**Rules:** test-first; commit at each objective when `python -m pytest -q`, the frontend unit tests, `npx next build` and `npx next lint` pass.

## Problems found

| # | Problem | Evidence |
| --- | --- | --- |
| C1 | **"Cannot read properties of undefined (reading 'split')" on every shortlist.** Recommendations name the player in `player_name`, but `fetchRecommendations` passes them to `toPlayer`, which reads `raw.name.split(...)`. | `api.ts` `toPlayer`; `POST /recommendations` response |
| C2 | **An empty budget or age box shows "[object Object]".** An empty number box becomes 0, the API rejects it with a list of errors, and the list is turned into text. | Real API: `budget: 0` returns 422 with a list `detail` |
| C3 | **An unknown club is accepted silently,** returning a shortlist for a club that doesn't exist. | `"Nowhere FC"` returns 200 with 10 players |
| C4 | **Switching clubs quickly can show the wrong club's squad needs,** because there's no check for stale responses. | Same pattern as the earlier player-search bug |
| C5 | **Results stay on screen after the brief changes,** with no label saying which brief they're for. | Recruitment component |
| C6 | **The score breakdown is returned but never shown,** and strengths and weaknesses look identical. | `score_breakdown` is in the response |
| C7 | **The budget is typed in raw euros** (35000000). | Form |

The backend audit on real data found no other faults:
- Needs load for all 136 clubs.
- 165 shortlists (5 clubs × 11 positions × 3 budgets) were all non-empty, within budget and age, the right position, without the requesting club's players, with scores from 0 to 100, and at most 2.3 seconds each.

## Objective 1: shortlists render (C1)

- [x] `lib/recruitment.ts` `toRecommendation(raw)` maps a recommendation, including `player_name`, the score breakdown, strengths and weaknesses. `fetchRecommendations` uses it.
- [x] Unit tests (`npm test`) cover the real response shape and missing optional fields.

## Objective 2: invalid briefs are explained (C2, C3)

- [x] `validateBrief` checks the brief before sending: a club is chosen, the position is known, the budget is above zero, and the maximum age is between 15 and 45. The form shows a readable message.
- [x] `POST /recommendations` returns 404 for a club outside the club list, with a clear message.

## Objective 3: a tab you can trust (C4–C7)

- [x] Squad needs ignore stale responses.
- [x] Results are labelled with the brief they answer, and cleared when the club or position changes.
- [x] Each target shows its score breakdown, and strengths and weaknesses are labelled.
- [x] The budget is entered in € millions. Clicking a needed position fills it into the brief.

## Objective 4: check it end to end

- [x] All checks pass. Run the real API and frontend, and exercise the tab's requests on real data.

## Results

The results are recorded below as each objective completes.

**Objective 1 (done).**
- **Cause confirmed on real data:** a real `POST /recommendations` item has no `name` field (it's `undefined`), and `toPlayer` called `.split` on it.
- **Fix:** `lib/recruitment.ts` `toRecommendation` maps the real shape, including `player_name` and the score breakdown, and turns missing optional fields into null or empty. `fetchRecommendations` now takes a `Brief` (budget in € millions) and returns `Recommendation[]`. The shared `toPlayer` is unchanged.
- **Tests:** `npm test` (new) passes 4 tests, run with the project's own TypeScript and `node --test`, with no new dependencies. A real Arsenal FC centre-forward shortlist maps all 10 players, led by Ayase Ueda (score 80).
- `next build` and `next lint` are clean, and the `page.tsx` changes are only in `Recruitment` and its imports.

**Objective 2 (done).**
- The form calls `validateBrief` before sending. An empty or zero budget, or an age outside 15–45, now shows a readable message (for example "Enter a budget above €0m.") instead of "[object Object]". The form uses `noValidate`, so the app's message is shown rather than the browser silently blocking the submit.
- `POST /recommendations` returns 404 "Unknown club 'Nowhere FC'; choose one from GET /clubs" for clubs outside the club list. Before, it returned a shortlist.
- `pytest`: 274 passed. `npm test`: 4 passed. `next build` and `next lint` are clean.

**Objective 3 (done).**
- Squad needs ignore stale responses, and show "Loading squad needs…" while they load.
- Each needed position is a button that fills the brief's position.
- A shortlist is labelled, for example "10 targets for Centre-Forward for Arsenal FC · budget up to €60m · age 27 or under". It's cleared when the club or position changes.
- Each target shows four score bars (performance, regular starter, value for money, age and potential), with strengths and weaknesses labelled "Strength" and "Watch".
- The budget is entered in € millions.
- `npm test`: 4 passed. `next build` and `next lint` are clean. The diff only touches `Recruitment`, its new `ScoreBars` helper and the recruitment imports.

**Objective 4 (done).** Ran the real API and the built frontend, and called every request the tab makes from `http://localhost:3000`:
- **Basics:** the page returns 200. `/clubs` returns 136 clubs and `/positions` returns 11.
- **Arsenal FC's needs:** none flagged, so the tab shows "No urgent needs".
- **A shortlist:** `POST /recommendations` (Centre-Forward, €60m, age 27 or under) returns 200 in 1.1 seconds, with the right `access-control-allow-origin` header. Mapped with `toRecommendation`, it's led by Ayase Ueda (Feyenoord, score 80), Estéban Lepaul and Donyell Malen.
- **Unknown club:** 404 with "Unknown club 'Nowhere FC'; choose one from GET /clubs".
- No tracebacks in the API log.
- **Checks:** `pytest` 274 passed, `npm test` 4 passed, `next build` and `next lint` clean.
- **Not checked:** clicking through in a browser, since no browser automation is available.
