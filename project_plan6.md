# Project plan 6: make the non-research features work, section by section

**Scope:** player valuation, club recruitment and custom analysis. **The AI researcher is not touched:** no changes to `research/`, `backend/routes/research.py`, `backend/routes/assistant.py`, the `Research` component or `ResearchDetail.tsx`, or the research and assistant functions in `api.ts`.

**Rules:** test-first; commit at each objective when `python -m pytest -q`, `npx next build` and `npx next lint` pass.

## Section 1: player valuation

### Problems found

| # | Problem | Evidence |
| --- | --- | --- |
| P1 | **The search box appears not to work.** Each keystroke sends a request, and whichever response arrives last is shown. Broad queries ("s", "sa") return 50 players and take about 0.11 seconds; the full query ("saka") takes about 0.01 seconds. The older, broader lists arrive last and overwrite the correct result. | Backend timings on real data, and `useEffect(() => searchPlayers(query).then(setPlayers))` with no stale check |
| P2 | **The players on the left are arbitrary.** With an empty search, the list is the first 50 rows of the data file in storage order. | `frame.loc[mask].head(50)` |
| P3 | **Search results aren't ranked.** "salah" lists Mohamed Salah fourth, and "mbappe" lists Ethan Mbappé before Kylian. | Real-data queries |
| P4 | **Search includes players outside the project's leagues** (for example, someone now at Newell's Old Boys). The brief restricts the data to the six leagues. | `/players` uses all active players |
| P5 | **The profile shows a league that doesn't belong to the current club.** It's the league of the player's latest season in the data, not their current club's. | Kökçü: Beşiktaş · PO1 |
| P6 | **Quickly selecting another player can show the previous player's profile or forecast,** for the same stale-response reason as P1. | Same pattern in the profile effect |

### Objective 1.1: a defined, ranked player list (backend)

- [x] **Who is in the list:** active players (a season in the last two) whose current club is in one of the six leagues (`recruitment.scope`, the same rule as club recruitment).
- [x] **Empty search:** the 50 most valuable players by current market value.
- [x] **With a search** (case- and accent-insensitive), ranked:
  1. full-name match;
  2. a name word that starts with the query;
  3. the query appears anywhere in the name.

  Within each tier, higher market value comes first. At most 50 results.
- [x] **Profile league** is the current club's league (from the club table), falling back to the season's league.
- [x] **CORS:** allow both `localhost:3000` and `127.0.0.1:3000` by default.

**Accept:** route tests for the default list, ranking, scope and league; on real data, "salah" returns Mohamed Salah first and "mbappe" returns Kylian first.

### Objective 1.2: a search box that works (frontend)

- [x] Wait 250 ms after typing stops before searching, and ignore any response that isn't for the latest query.
- [x] Profile, forecast and destination loads ignore responses for a player who is no longer selected.
- [x] Explain the list above it: "The 50 most valuable players in the six leagues", or "N players matching 'x'". Add a clear button, highlight the selected player, and keep loading, empty and error states.

**Accept:** the frontend builds and lints, and the stale-response logic is in one small, readable helper.

### Objective 1.3: check it end to end

- [x] Start the API and the frontend. Call the API from the frontend's origin (CORS), run the search queries and load a profile on real data.
- [x] Record the results below.

## Results

The results are recorded below as each objective completes.

**Objective 1.1 (done).**
- `pytest`: 273 passed, including 5 new route tests for the default list, ranking, full-name priority, scope and the club's league.
- **Real data:**

  | Search | Results |
  | --- | --- |
  | (empty) | The 50 most valuable players: Lamine Yamal, Erling Haaland, Kylian Mbappé… |
  | "salah" | Mohamed Salah first |
  | "mbappe" | Kylian, then Ethan |
  | "saka" | Bukayo Saka, then Wan-Bissaka |
  | "lautaro" | Lautaro Martínez (Inter, IT1) |

- Searches take 0.01–0.02 seconds; the default and one-letter lists take 0.15–0.33 seconds.
- The profile league is now the current club's league.

**Objective 1.2 (done).**
- `next build` and `next lint` are clean, and every changed line is in `PlayerCard`, `useDebounced` or `Valuation`; the `Research` component is untouched.
- The search waits 250 ms after typing stops. Each effect's cleanup marks older requests stale, so a slow response can no longer overwrite a newer search or a newly selected player.
- A caption explains the list: "The 50 most valuable players at clubs in the six leagues", or "N players matching 'x', best name match first".
- Added a Clear button, highlighting for the selected card (`aria-pressed`), an empty-results message and an `aria-live` status.

**Objective 1.3 (done).** Ran the real API (`uvicorn`) and the built frontend (`next start`) on real data, and checked them over HTTP:
- **The app's requests are accepted:** `/players` answers from both `http://localhost:3000` and `http://127.0.0.1:3000`, with the right `access-control-allow-origin` header. The frontend page returns 200.
- **The bug reproduced:** sending "s", "sa", "sak" and "saka" at once, "saka" arrived first (0.07s) and "s" and "sa" last (0.37–0.39s). This is exactly what overwrote the results before; the new frontend only accepts the latest search's response.
- **Searches over HTTP:**
  - Empty: Lamine Yamal and Erling Haaland first.
  - "salah": Mohamed Salah first.
  - "kylian mbapp": Kylian Mbappé.
  - "lautaro": Lautaro Martínez (IT1).
  - "de bruyne": Kevin De Bruyne (IT1, Napoli).
- **Bukayo Saka's profile:** Arsenal FC (GB1), predicted €110m (previous-valuation baseline), 8 seasons of statistics and 24 valuations. The forecast has high confidence (1 season ahead: €84.7m–€122m, median €101m). There are 130 destinations for window 1, led by Aston Villa.
- **Not checked:** clicking through in a browser. No browser automation is available, so the typing behaviour was checked by build and lint, by reading the code, and by the HTTP timings above.
