"""Suitability scoring: turns each candidate into a 0-100 score.

    S = w_P * performance + w_T * tactical_fit + w_V * value_for_money + w_A * age_potential

Each component is scored 0-100 relative to the other candidates. Weights come
from config.WEIGHTS unless overridden.
"""

import pandas as pd

from recruitment import config


def score_candidates(
    candidates: pd.DataFrame,
    requirements: dict,
    weights: dict | None = None,
) -> pd.DataFrame:
    """Return `candidates` with one column per component plus `suitability_score`.

    Expects a `predicted_value` column already on `candidates`.
    """
    weights = weights or config.WEIGHTS
    # TODO step 3: score each component 0-100, combine with weights, round to int.
    raise NotImplementedError


def explain(scored_player: pd.Series) -> tuple[list[str], list[str]]:
    """Return (strengths, weaknesses) for one scored player, built from real numbers only."""
    # TODO step 4: derive from component scores and the player's actual stats.
    raise NotImplementedError
