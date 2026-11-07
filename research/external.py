"""Validate precomputed EUR comparisons; callers retain responsibility for inference."""

import math
import re

from research import config


def normalize_external_result(raw):
    """Require three or more independent test seasons and documented computed evidence."""
    if not isinstance(raw, dict):
        raise ValueError("External result must be an object")
    required = {"id", "question", "metric", "baseline_label", "challenger_label",
                "improvement_eur", "ci_95", "p_value", "p_value_method", "per_season"}
    if required - raw.keys():
        raise ValueError(f"Missing external fields: {sorted(required - raw.keys())}")
    if set(raw) - required:
        raise ValueError(f"Unknown external fields: {sorted(set(raw) - required)}")
    if not isinstance(raw["id"], str) or not re.fullmatch(r"R[A-Za-z0-9_-]{1,39}", raw["id"]):
        raise ValueError("External id must start with R and contain 2-40 letters, digits, '-' or '_'")
    for key in ("question", "baseline_label", "challenger_label", "p_value_method"):
        if not isinstance(raw[key], str) or not raw[key].strip():
            raise ValueError(f"{key} must be a non-empty string")
    if raw["metric"] not in ("mae", "mean_value_change_eur"):
        raise ValueError("metric must be mae or mean_value_change_eur")

    def number(value, name):
        if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
            raise ValueError(f"{name} must be finite and numeric")
        return float(value)

    improvement = number(raw["improvement_eur"], "improvement_eur")
    interval = raw["ci_95"]
    if not isinstance(interval, (list, tuple)) or len(interval) != 2:
        raise ValueError("ci_95 must contain two bounds")
    low, high = [number(v, "ci_95") for v in interval]
    if low > high:
        raise ValueError("ci_95 bounds must be ordered")
    p = number(raw["p_value"], "p_value")
    if not 0 <= p <= 1:
        raise ValueError("p_value must be between 0 and 1")
    seasons = raw["per_season"]
    if not isinstance(seasons, list) or len(seasons) < config.MIN_TEST_SEASONS:
        raise ValueError("per_season requires at least three test seasons")
    normalized, seen = [], set()
    for row in seasons:
        if not isinstance(row, dict) or set(row) != {"season", "improvement_eur", "observations"}:
            raise ValueError("Each season requires season, improvement_eur and observations")
        season = row["season"]
        if not isinstance(season, str) or season not in config.WALK_FORWARD_SEASONS or season in seen:
            raise ValueError("Test seasons must be unique walk-forward seasons, excluding the final season")
        seen.add(season)
        count = row["observations"]
        if type(count) is not int or count <= 0:
            raise ValueError("observations must be a positive integer")
        gap = number(row["improvement_eur"], "season improvement_eur")
        normalized.append({**row, "improvement_eur": gap, "challenger_won": gap > 0})
    count = sum(r["observations"] for r in normalized)
    weighted = sum(r["improvement_eur"] * r["observations"] for r in normalized) / count
    if not math.isclose(improvement, weighted, rel_tol=1e-9, abs_tol=1):
        raise ValueError("improvement_eur must equal the observation-weighted season improvement (within EUR 1)")
    wins = sum(r["challenger_won"] for r in normalized)
    return {**raw, "source": "external", "submitted_by": "recruitment",
            "improvement_eur": improvement, "ci_95": [low, high], "p_value": p,
            "per_season": normalized, "rows": count, "seasons_won_count": wins,
            "test_seasons_count": len(normalized), "seasons_won": f"{wins}/{len(normalized)}",
            "final_holdout": None, "chance_baseline": None}
