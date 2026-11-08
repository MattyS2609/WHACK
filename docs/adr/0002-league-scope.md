# ADR 0002: League scope is the top five leagues plus the Eredivisie

- Status: Accepted. Supersedes [ADR 0001](0001-league-scope.md) on league scope; ADR 0001's decision on minutes played still stands.
- Date: 2026-11-08

## Context

ADR 0001 kept the Primeira Liga (PO1) and left out Serie A (IT1), saying IT1 was not in the source. That was wrong. The downloaded Transfermarkt archive has 5,320 IT1 games for 2012–2025, the same coverage as the Premier League. The team wants Europe's top five leagues, plus the Eredivisie. The Primeira Liga is not one of the top five.

## Decision

The project's domestic leagues are:

| Code | League |
| --- | --- |
| GB1 | Premier League |
| ES1 | La Liga |
| IT1 | Serie A |
| L1 | Bundesliga |
| FR1 | Ligue 1 |
| NL1 | Eredivisie |

- The Primeira Liga (PO1) is removed.
- The continental and international competitions CL, EL, USC, FIWC and EURO stay, for cross-competition context only. For FIWC and EURO, only quarter-finals, semi-finals and finals are kept.
- `data/contracts.py` (`DOMESTIC_LEAGUES`, `CONTEXT_COMPETITIONS`) is the only place the leagues are listed. The pipeline, valuation features, recruitment scope and research report all derive from it.

## Consequences

- The data, model, research report and recruitment backtests were rebuilt.
- The pattern of research verdicts is unchanged:
  - H1, H3 and H5 are real.
  - H2 and H4 are not supported.
  - R1 is real.
  - R2 is lucky.
- Club recruitment only offers clubs, and shortlists players, from the six leagues.
- Players whose only games in a season were continental appearances for a club outside the six leagues remain in the data for context. They have no domestic league in training, and are never offered in recruitment.
