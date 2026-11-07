"""Suitability scoring: turns each candidate into a 0-100 score.

    S = w_P * performance + w_T * tactical_fit + w_V * value_for_money + w_A * age_potential

Scores are percentiles against a reference pool: every player in the requested
position (recommend_players passes this in). So "performance 80" means better
than 80% of players in that position, regardless of who else made the shortlist.

Components, using only stats Transfermarkt provides:
    performance      percentile of goals + assists per 90 (or only the preferred stats)
    tactical_fit     percentile of minutes played, as evidence of being a regular starter
    value_for_money  quality (average of the two above) compared with price percentile:
                     50 + (quality - price) / 2, so good-and-cheap scores high
    age_potential    fixed scale: 100 at AGE_FULL_SCORE or younger, 0 at AGE_ZERO_SCORE or older
"""

import numpy as np
import pandas as pd

from recruitment import config

COL = config.COLUMNS


def score_candidates(
    candidates: pd.DataFrame,
    requirements: dict,
    weights: dict | None = None,
    reference: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Return `candidates` with one column per component plus an int `suitability_score`.

    Expects a `predicted_value` column on `candidates`. `reference` is the pool to
    compare against (defaults to the candidates themselves); its prices come from
    its market value column. Raises ValueError for unknown, negative or all-zero weights.
    """
    weights = resolve_weights(weights)
    if reference is None:
        reference = candidates
    stats = supported_attributes(requirements.get("preferred_attributes")) or config.PERFORMANCE_STATS
    minutes = COL["minutes_played"]

    performance = _percentile(_per_90(candidates, stats), _per_90(reference, stats))
    tactical_fit = _percentile(candidates[minutes], reference[minutes])
    price = _percentile(candidates["predicted_value"], reference[COL["market_value"]])
    quality = (performance + tactical_fit) / 2
    value_for_money = (50 + (quality - price) / 2).clip(0, 100)
    age_potential = _age_score(candidates[COL["age"]])

    scored = candidates.assign(
        performance=performance,
        tactical_fit=tactical_fit,
        value_for_money=value_for_money,
        age_potential=age_potential,
    )
    total = sum(scored[name] * weight for name, weight in weights.items())
    return scored.assign(suitability_score=total.round().astype(int))


def resolve_weights(overrides: dict | None = None) -> dict:
    """Merge `overrides` into the default weights and rescale them to sum to 1."""
    unknown = set(overrides or {}) - set(config.WEIGHTS)
    if unknown:
        raise ValueError(
            f"Unknown weight(s): {', '.join(sorted(unknown))}. Valid: {', '.join(config.WEIGHTS)}"
        )
    merged = {**config.WEIGHTS, **(overrides or {})}
    if any(w < 0 for w in merged.values()):
        raise ValueError("Weights cannot be negative")
    total = sum(merged.values())
    if total <= 0:
        raise ValueError("At least one weight must be above zero")
    return {name: w / total for name, w in merged.items()}


def supported_attributes(preferred: list[str] | None) -> list[str]:
    """Return the preferred attributes the dataset can actually measure."""
    return [a for a in (preferred or []) if a in config.PERFORMANCE_STATS]


def explain(scored_player: pd.Series) -> tuple[list[str], list[str]]:
    """Return (strengths, weaknesses) for one scored player, built from real numbers only."""
    # TODO step 4: derive from component scores and the player's actual stats.
    raise NotImplementedError


def _per_90(players: pd.DataFrame, stats: list[str]) -> pd.Series:
    """Chosen stats per 90 minutes, treating low-minute players as having MIN_MINUTES_FOR_RATE."""
    output = players[[COL[s] for s in stats]].sum(axis=1)
    minutes = players[COL["minutes_played"]].clip(lower=config.MIN_MINUTES_FOR_RATE)
    return output / minutes * 90


def _percentile(values: pd.Series, reference: pd.Series) -> pd.Series:
    """Percent of `reference` below each value, counting ties as half. Equal to all -> 50."""
    ref = np.sort(reference.dropna().to_numpy(dtype=float))
    if len(ref) == 0:
        return pd.Series(50.0, index=values.index)
    vals = values.to_numpy(dtype=float)
    below = np.searchsorted(ref, vals, side="left")
    at_or_below = np.searchsorted(ref, vals, side="right")
    return pd.Series((below + at_or_below) / 2 / len(ref) * 100, index=values.index)


def _age_score(ages: pd.Series) -> pd.Series:
    span = config.AGE_ZERO_SCORE - config.AGE_FULL_SCORE
    return ((config.AGE_ZERO_SCORE - ages) / span * 100).clip(0, 100)
