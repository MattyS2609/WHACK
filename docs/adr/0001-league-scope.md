# ADR 0001: League scope and minutes availability

- Status: Superseded on league scope by [ADR 0002](0002-league-scope.md) (Serie A in, Primeira Liga out). The minutes decision still stands.
- Date: 2026-11-07

## Context

The project brief described Europe's top five leagues, but the available
Transfermarkt snapshot provides six selected domestic competitions:
GB1, ES1, L1, FR1, NL1, and PO1. The same source also contains useful
continental and international competitions. The source supplies
minutes_played for appearance rows, but some rows can have missing minutes.

## Decision

The pipeline keeps the six available domestic competitions and the agreed
continental/international codes CL, EL, USC, FIWC, and EURO. For FIWC and EURO,
only quarter-finals, semi-finals, and finals are retained.

Minutes played is an available feature and may be used when observed. Missing,
invalid, or zero minutes are not replaced with guesses: totals remain unknown
where an underlying statistic is unknown, and per-90 metrics remain empty when
minutes are unavailable or zero.

## Consequences

The brief describes the six domestic competitions instead of claiming a
complete top-five-league dataset or including unavailable IT1. Models may use
minutes played, but must preserve missingness and report reduced confidence
when the supporting history is thin.
