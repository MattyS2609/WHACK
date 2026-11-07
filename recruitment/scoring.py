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

    performance = percentile(per_90(candidates, stats), per_90(reference, stats))
    tactical_fit = percentile(candidates[minutes], reference[minutes])
    price = percentile(candidates["predicted_value"], reference[COL["market_value"]])
    quality = (performance + tactical_fit) / 2
    value_for_money = (50 + (quality - price) / 2).clip(0, 100)
    age_potential = _age_score(candidates[COL["age"]])
    if "forecast_growth_pct" in candidates:
        age_potential = ((age_potential + candidates["forecast_growth_pct"] + 50) / 2).clip(0, 100)

    scored = candidates.assign(
        output_per_90=per_90(candidates, stats, floor=0),  # true rate, for explanations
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


def explain(player: dict, requirements: dict) -> tuple[list[str], list[str]]:
    """Return (strengths, weaknesses) for one row of score_candidates() output.

    A part scoring >= config.STRENGTH_AT is a strength, <= config.WEAKNESS_AT a weakness,
    each stated with the real figure behind it. Strongest/weakest first.
    """
    stats = supported_attributes(requirements.get("preferred_attributes")) or config.PERFORMANCE_STATS
    where = f"players at {player.get(COL['position'], 'this position')}"
    minutes = int(player[COL["minutes_played"]])
    rate = f"{player['output_per_90']:.2f} {' + '.join(stats)} per 90"
    price = _money(player["predicted_value"])
    quality = round((player["performance"] + player["tactical_fit"]) / 2)
    age = int(player[COL["age"]])

    perf, mins = round(player["performance"]), round(player["tactical_fit"])
    lines = {
        "performance": (
            f"Strong output: {rate}, better than {perf}% of {where}",
            f"Low output: {rate}, better than only {perf}% of {where}",
        ),
        "tactical_fit": (
            f"Regular starter: {minutes:,} minutes played, more than {mins}% of {where}",
            f"Limited minutes: {minutes:,} played, fewer than {100 - mins}% of {where}",
        ),
        "value_for_money": (
            f"Good value: {price} predicted value for a quality rating of {quality}/100",
            f"Expensive for output: {price} predicted value for a quality rating of {quality}/100",
        ),
        "age_potential": (
            f"Young with room to develop: age {age}",
            f"Older player: age {age}, so less long-term and resale value",
        ),
    }

    if pd.isna(player["output_per_90"]):
        lines.pop("performance")
    strengths = [(player[k], good) for k, (good, _) in lines.items() if player[k] >= config.STRENGTH_AT]
    weaknesses = [(player[k], bad) for k, (_, bad) in lines.items() if player[k] <= config.WEAKNESS_AT]
    if pd.isna(player["output_per_90"]):
        weaknesses.append((-1, "Performance statistics are missing; output score is neutral"))
    if minutes < config.MIN_MINUTES_FOR_RATE:
        weaknesses.append((-1, f"Small sample: only {minutes:,} minutes, so per-90 stats are less reliable"))

    return (
        [text for _, text in sorted(strengths, key=lambda x: -x[0])],
        [text for _, text in sorted(weaknesses, key=lambda x: x[0])],
    )


def per_90(players: pd.DataFrame, stats: list[str], floor: int = config.MIN_MINUTES_FOR_RATE) -> pd.Series:
    """Chosen stats per 90 minutes. Players below `floor` minutes are treated as having `floor`."""
    output = players[[COL[s] for s in stats]].sum(axis=1, min_count=len(stats))
    minutes = players[COL["minutes_played"]].clip(lower=max(floor, 1))
    return (output / minutes * 90).where(players[COL["minutes_played"]] > 0, 0.0)


def _money(eur: float) -> str:
    return f"€{eur / 1e6:.1f}m" if eur >= 1e6 else f"€{eur / 1e3:.0f}k"


def percentile(values: pd.Series, reference: pd.Series) -> pd.Series:
    """Percent of `reference` below each value, counting ties as half. Equal to all -> 50."""
    ref = np.sort(reference.dropna().to_numpy(dtype=float))
    if len(ref) == 0:
        return pd.Series(50.0, index=values.index)
    vals = values.to_numpy(dtype=float)
    below = np.searchsorted(ref, vals, side="left")
    at_or_below = np.searchsorted(ref, vals, side="right")
    result = pd.Series((below + at_or_below) / 2 / len(ref) * 100, index=values.index)
    return result.where(values.notna(), 50.0)


def _age_score(ages: pd.Series) -> pd.Series:
    span = config.AGE_ZERO_SCORE - config.AGE_FULL_SCORE
    return ((config.AGE_ZERO_SCORE - ages) / span * 100).clip(0, 100)
