"""Hypotheses: a baseline config against a challenger config, judged real, lucky or inconclusive.

Format (project_plan.md section 6.3):
    {"id": "H3", "question": "...", "baseline": {config}, "challenger": {config},
     "metric": "mae", "submitted_by": "research-engine"}
"""

import re

import numpy as np
import pandas as pd

from research import config
from research.experiments import ExperimentRun, normalize_config, run_experiment
from research.statistics import (holm, judge, paired_bootstrap_ci, paired_permutation_p_value,
                                 shuffled_target_chance)

ALL_FEATURES = config.ALLOWED_FEATURES
WITHOUT_AGE = [f for f in ALL_FEATURES if f != "age_at_season_start"]

BUILTIN_HYPOTHESES = [
    {
        "id": "H1",
        "question": "Does a player's previous valuation predict their next value more accurately than performance statistics alone?",
        "baseline": {"model": "xgboost", "features": config.PERFORMANCE_FEATURES},
        "challenger": {"model": "previous_value"},
    },
    {
        "id": "H2",
        "question": "Does combining previous valuation with performance trends improve predictions over previous valuation alone?",
        "baseline": {"model": "previous_value"},
        "challenger": {"model": "xgboost", "features": ALL_FEATURES},
    },
    {
        "id": "H3",
        "question": "Is XGBoost more accurate than Random Forest for predicting player market values?",
        "baseline": {"model": "random_forest", "features": ALL_FEATURES},
        "challenger": {"model": "xgboost", "features": ALL_FEATURES},
    },
    {
        "id": "H4",
        "question": "Do different player positions need different valuation models?",
        "baseline": {"model": "xgboost", "features": ALL_FEATURES},
        "challenger": {"model": "xgboost", "features": ALL_FEATURES, "position_specific": True},
    },
    {
        "id": "H5",
        "question": "Does knowing a player's age improve predictions of their future market value?",
        "baseline": {"model": "xgboost", "features": WITHOUT_AGE},
        "challenger": {"model": "xgboost", "features": ALL_FEATURES},
    },
]


def normalize_hypothesis(raw: dict, submitted_by: str = "research-engine") -> dict:
    """Validate a hypothesis and its two configs. Raises ValueError with a reason."""
    if not isinstance(raw, dict):
        raise ValueError("Hypothesis must be an object")
    unknown = set(raw) - {"id", "question", "baseline", "challenger", "metric", "submitted_by"}
    if unknown:
        raise ValueError(f"Unknown hypothesis field(s): {', '.join(sorted(unknown))}")
    hypothesis_id = raw.get("id")
    if not isinstance(hypothesis_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", hypothesis_id):
        raise ValueError("id must be 1-40 letters, digits, '-' or '_'")
    question = raw.get("question")
    if not isinstance(question, str) or not question.strip():
        raise ValueError("question must be a non-empty string")
    if raw.get("metric", "mae") != "mae":
        raise ValueError("Only metric 'mae' is supported")
    try:
        baseline = normalize_config(raw.get("baseline"))
    except ValueError as error:
        raise ValueError(f"baseline: {error}") from error
    try:
        challenger = normalize_config(raw.get("challenger"))
    except ValueError as error:
        raise ValueError(f"challenger: {error}") from error
    if baseline["test_seasons"] != challenger["test_seasons"]:
        raise ValueError("baseline and challenger must use the same test seasons")
    if baseline == challenger:
        raise ValueError("baseline and challenger are identical")
    return {"id": hypothesis_id, "question": question.strip(), "baseline": baseline,
            "challenger": challenger, "metric": "mae",
            "submitted_by": str(raw.get("submitted_by") or submitted_by)}


def describe(cfg: dict) -> str:
    """Short human label for a config, used in explanations."""
    if cfg["model"] == "previous_value":
        return "the previous-valuation baseline"
    if cfg["model"] == "median":
        return "the median baseline"
    name = {"xgboost": "XGBoost", "random_forest": "Random Forest"}[cfg["model"]]
    detail = f"{len(cfg['features'])} features"
    if cfg["position_specific"]:
        detail += ", one model per position"
    return f"{name} ({detail})"


def compare(hypothesis: dict, baseline: ExperimentRun, challenger: ExperimentRun) -> dict:
    """Raw comparison statistics. Holm adjustment and verdict are added by `finalize`."""
    b, c = baseline.predictions, challenger.predictions
    if not np.array_equal(b["row_id"].to_numpy(), c["row_id"].to_numpy()):
        raise ValueError("Baseline and challenger were not evaluated on the same rows")
    actual = b["actual"].to_numpy()
    b_err, c_err = np.abs(b["predicted"].to_numpy() - actual), np.abs(c["predicted"].to_numpy() - actual)
    improvement = b_err - c_err

    per_season = []
    for season in sorted(b["season"].unique()):
        mask = (b["season"] == season).to_numpy()
        per_season.append({"season": season, "baseline_mae": float(b_err[mask].mean()),
                           "challenger_mae": float(c_err[mask].mean()),
                           "challenger_won": bool(c_err[mask].mean() < b_err[mask].mean())})
    wins = sum(s["challenger_won"] for s in per_season)
    players = b["player_id"].to_numpy()
    p_value = paired_permutation_p_value(improvement, players)
    p_value_reverse = paired_permutation_p_value(-improvement, players)  # "is the baseline better?"
    chance = shuffled_target_chance(actual, b["predicted"].to_numpy(), c["predicted"].to_numpy(),
                                    b["season"].to_numpy())

    fb, fc = baseline.final_predictions, challenger.final_predictions
    final_b = float(np.abs(fb["predicted"] - fb["actual"]).mean())
    final_c = float(np.abs(fc["predicted"] - fc["actual"]).mean())
    return {
        "id": hypothesis["id"],
        "question": hypothesis["question"],
        "submitted_by": hypothesis["submitted_by"],
        "metric": "mae",
        "baseline": hypothesis["baseline"],
        "challenger": hypothesis["challenger"],
        "baseline_label": describe(hypothesis["baseline"]),
        "challenger_label": describe(hypothesis["challenger"]),
        "baseline_experiment": baseline.id,
        "challenger_experiment": challenger.id,
        "baseline_mae": float(b_err.mean()),
        "challenger_mae": float(c_err.mean()),
        "baseline_rmse": float(np.sqrt(((b["predicted"] - b["actual"]) ** 2).mean())),
        "challenger_rmse": float(np.sqrt(((c["predicted"] - c["actual"]) ** 2).mean())),
        "improvement_eur": float(improvement.mean()),
        "ci_95": list(paired_bootstrap_ci(improvement, players)),
        "seasons_won": f"{wins}/{len(per_season)}",
        "seasons_won_count": wins,
        "test_seasons_count": len(per_season),
        "per_season": per_season,
        "p_value": p_value,
        "p_value_reverse": p_value_reverse,
        "chance_baseline": {**chance, "note": "Improvement seen when true values are shuffled within "
                            "each season: what luck and prediction spread alone produce."},
        "rows": int(len(actual)),
        "players": int(b["player_id"].nunique()),
        "final_holdout": {
            "season": config.FINAL_SEASON, "baseline_mae": final_b, "challenger_mae": final_c,
            "improvement_eur": final_b - final_c,
            "note": "Confirmation only; never used for the verdict or any model choice.",
        },
    }


def finalize(results: list[dict]) -> list[dict]:
    """Holm-adjust p-values (and reverse p-values) across every hypothesis tested, then apply the verdict rule."""
    if not results:
        return []
    adjusted = holm([r["p_value"] for r in results])
    # The reverse test ("is the baseline better?") is a second family, Holm-adjusted on its own.
    reverse = [i for i, r in enumerate(results) if isinstance(r.get("p_value_reverse"), (int, float))]
    reverse_adjusted = dict(zip(reverse, holm([results[i]["p_value_reverse"] for i in reverse]))) if reverse else {}
    return [judge({**r, "p_adjusted": p, "p_adjusted_reverse": reverse_adjusted.get(i),
                   "reverse_hypotheses_tested": len(reverse)}, len(results))
            for i, (r, p) in enumerate(zip(results, adjusted))]


def run_hypotheses(hypotheses: list[dict], data: pd.DataFrame,
                   runs: dict[str, ExperimentRun] | None = None) -> tuple[list[dict], dict[str, ExperimentRun]]:
    """Run each hypothesis, reusing identical experiments. Returns (raw results, runs by id)."""
    runs = {} if runs is None else runs
    results = []
    for raw in hypotheses:
        hypothesis = normalize_hypothesis(raw, raw.get("submitted_by", "research-engine"))
        sides = []
        for cfg in (hypothesis["baseline"], hypothesis["challenger"]):
            run = next((r for r in runs.values() if r.config == cfg), None) or run_experiment(cfg, data)
            runs[run.id] = run
            sides.append(run)
        results.append(compare(hypothesis, *sides))
    return results, runs
