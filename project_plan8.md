# Project plan 8: small, safe improvements

An analysis of `main` for defects that can be fixed without changing any interface or intended behaviour. Each fix is small, tested and committed on its own.

## Analysis

| # | Finding | Evidence | Risk of the fix |
| --- | --- | --- | --- |
| S1 | **`formatMoney` mangles negative and borderline amounts.** −€5.5m shows as "€-5551k", and 999,999 as "€1000k". The research page shows negative improvements, so this is visible. | `value >= 1000000 ? … : €${Math.round(value / 1000)}k` | Very low. Positive output is unchanged; it's a pure function with unit tests. |
| S2 | **Validation errors show "[object Object]"** in any tab. FastAPI returns a list for invalid input (for example, custom analysis with age 0), and the request helper converts it straight to text. | `/custom-player/analyse` with age 0 returns 422 with a list `detail` | Very low. String details are unchanged; list details become readable. |
| S3 | **The player profile re-reads the 19 MB valuation history** on every request (0.1–0.3 seconds). It uses a path relative to the current working directory, so if the API is started from another folder, history comes back empty without any error. | `Path("data/processed/valuation_history.csv")` in `players.py` | Low. The response shape is unchanged; the file is loaded once and reloaded when it changes. |
| S4 | **Stale documentation.** The recruitment docs say league is unavailable (it isn't), and that `players.py` still has duplicate routes (they were removed). The README doesn't mention `npm test`. | `recruitment/README.md:73`, `INTEGRATION.md:239`, `INTEGRATION.md:293` | None; text only. |

**Checked and left alone:**
- Every endpoint answers in under 0.3 seconds.
- Bad player IDs and windows return clear 404 and 422 messages.
- The only test warning is Starlette's `httpx` deprecation. Fixing it means changing a dependency, which is too risky for this pass.
- Upgrading Next.js for its security advisory could break the build, so it isn't in this pass either.

## Fixes

- [x] **S1** `frontend/lib/format.ts` `formatMoney`, re-exported from `api.ts`, with unit tests.
- [x] **S2** `describeError` in `frontend/lib/format.ts`, used by `request` in `api.ts`, with unit tests.
- [x] **S3** Valuation history read from `DATA_DIR` and cached per file version, with a backend test run from a different working directory.
- [x] **S4** Fix the stale lines in the recruitment docs, and add `npm test` to the README.

## Results

The results are recorded below as each fix completes.

**S1 and S2 (done; they share `lib/format.ts`).**
- `formatMoney` now shows −€5,551,000 as "-€5.6m" and 999,999 as "€1m". Compared on 100,000 random positive amounts, the only output that changed was the intended "€1000k" → "€1m" case.
- `request` now shows validation errors as, for example, "age: Input should be greater than 0".
- `api.ts` keeps exporting `formatMoney`, so no caller changed.
- `npm test`: 10 passed (6 new). `next build` and `next lint` are clean.

**S3 (done).**
- The history path is now absolute (`DATA_DIR`), and the file is grouped by player once per version (modification time and size).
- **On real data,** the history is identical to the old method for Saka (24 valuations), Kökçü (25) and Abdelli (20).
- **Speed:** after the first request (1.35 seconds, which also warms the other caches), each profile takes about 0.01 seconds, down from 0.1–0.3.
- A new test confirms that history loads when the API runs from a different working directory. `pytest`: 275 passed.

**S4 (done).** The recruitment README and `INTEGRATION.md` now say league is available (and how recruitment uses it). The out-of-date note about duplicate routes in `players.py` is removed. The README lists `npm test`, lint and build.

**Final checks:** `pytest` 275 passed; `npm test` 10 passed; `next build` and `next lint` clean; the smoke demo passes every route on real data.
