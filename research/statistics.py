"""Real-or-lucky statistics for comparing a challenger with a baseline.

Improvement = baseline absolute error minus challenger absolute error, per test
prediction, in EUR. Positive means the challenger was more accurate.
"""

import math

import numpy as np
import pandas as pd

from research import config


def paired_bootstrap_ci(improvement: np.ndarray, players: np.ndarray,
                        samples: int = config.BOOTSTRAP_SAMPLES, seed: int = config.SEED) -> tuple[float, float]:
    """95% interval for the mean improvement, resampling whole players.

    A player's rows move together because repeated observations of one player are
    correlated; resampling rows independently would make intervals too narrow.
    """
    frame = pd.DataFrame({"player": players, "improvement": improvement})
    grouped = frame.groupby("player")["improvement"].agg(["sum", "count"])
    sums, counts = grouped["sum"].to_numpy(), grouped["count"].to_numpy()
    rng = np.random.default_rng(seed)
    estimates = []
    for start in range(0, samples, 200):
        picks = rng.integers(0, len(sums), size=(min(200, samples - start), len(sums)), dtype=np.int32)
        estimates.append(sums[picks].sum(axis=1) / counts[picks].sum(axis=1))
    low, high = np.quantile(np.concatenate(estimates), [0.025, 0.975])
    return float(low), float(high)


def paired_permutation_p_value(improvement: np.ndarray, players: np.ndarray,
                               permutations: int = config.PERMUTATIONS, seed: int = config.SEED) -> float:
    """One-sided p-value for "the challenger is more accurate than the baseline".

    If neither model is really better, which of the two errors belongs to which model
    is arbitrary. Each permutation randomly swaps them for every player (all of a
    player's rows together, since they are correlated) and recomputes the mean
    improvement. p = share of swaps that do at least as well as the real assignment.
    """
    frame = pd.DataFrame({"player": players, "improvement": improvement})
    sums = frame.groupby("player")["improvement"].sum().to_numpy()
    observed = sums.sum() / len(improvement)
    rng = np.random.default_rng(seed)
    null = []
    for start in range(0, permutations, 250):
        signs = rng.choice([-1.0, 1.0], size=(min(250, permutations - start), len(sums)))
        null.append(signs @ sums / len(improvement))
    null = np.concatenate(null)
    return float((1 + np.sum(null >= observed - 1e-9)) / (permutations + 1))


def shuffled_target_chance(actual: np.ndarray, baseline: np.ndarray, challenger: np.ndarray,
                           seasons: np.ndarray, permutations: int = config.PERMUTATIONS,
                           seed: int = config.SEED) -> dict:
    """Chance baseline: the "improvement" that appears when true values are shuffled.

    Within each test season, true values are shuffled across players, destroying any
    real link between inputs and outcomes, and the improvement is recomputed. Shows how
    large a gap luck and prediction spread alone produce. Descriptive evidence; the
    verdict's significance check uses paired_permutation_p_value.
    """
    rng = np.random.default_rng(seed)
    null_totals = np.zeros(permutations)
    for season in np.unique(seasons):
        mask = seasons == season
        y, b, c = actual[mask], baseline[mask], challenger[mask]
        for start in range(0, permutations, 250):
            count = min(250, permutations - start)
            shuffled = np.stack([rng.permutation(y) for _ in range(count)])
            null_totals[start:start + count] += (np.abs(shuffled - b) - np.abs(shuffled - c)).sum(axis=1)
    null = null_totals / len(actual)
    return {"mean_eur": float(null.mean()), "p95_eur": float(np.quantile(null, 0.95))}


def holm(p_values: list[float]) -> list[float]:
    """Holm step-down adjustment: controls the chance of any false 'real' across all tests."""
    m = len(p_values)
    order = np.argsort(p_values)
    adjusted = np.empty(m)
    running = 0.0
    for rank, index in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p_values[index]))
        adjusted[index] = running
    return [float(p) for p in adjusted]


def seasons_needed(test_seasons: int) -> int:
    return math.ceil(test_seasons * config.SEASON_WIN_SHARE - 1e-9)


def judge(result: dict, hypotheses_tested: int) -> dict:
    """Apply the verdict rule (project_plan.md section 6.3) to one result.

    Real: adjusted p < alpha, the 95% interval excludes zero, and the challenger
    wins at least two thirds of test seasons. Lucky: looks better (better average
    or raw p < alpha) but fails a check. Rejected: the same three checks in the
    other direction (Holm-adjusted reverse p < alpha, the interval is entirely below
    zero, and the baseline wins at least two thirds of seasons), so the baseline is
    genuinely better. Inconclusive: otherwise. Results without a reverse p-value
    (external results) can never be rejected.
    """
    low, high = result["ci_95"]
    wins, seasons = result["seasons_won_count"], result["test_seasons_count"]
    needed = seasons_needed(seasons)
    checks = {
        "significant": result["p_adjusted"] < config.ALPHA,
        "interval": low > 0,
        "consistent": wins >= needed,
    }
    looks_better = result["improvement_eur"] > 0 or result["p_value"] < config.ALPHA
    reverse_p = result.get("p_adjusted_reverse")
    baseline_wins = seasons - wins
    rejected = (isinstance(reverse_p, (int, float)) and reverse_p < config.ALPHA
                and high < 0 and baseline_wins >= needed)
    verdict = ("real" if all(checks.values()) else "lucky" if looks_better
               else "rejected" if rejected else "inconclusive")
    outcome = "challenger_better" if low > 0 else "baseline_better" if high < 0 else "no_clear_difference"

    interval = f"95% CI {money(low)} to {money(high)}"
    better, worse = result["challenger_label"], result["baseline_label"]
    if verdict == "real":
        text = (f"Real: {better} beat {worse} by {money(result['improvement_eur'])} per prediction on average "
                f"({interval}), won {wins}/{seasons} test seasons, and the gain is unlikely to be chance "
                f"(adjusted p = {result['p_adjusted']:.3f} across {hypotheses_tested} hypotheses).")
    elif verdict == "lucky":
        failed = []
        if not checks["interval"]:
            failed.append(f"the {interval} includes zero or less")
        if not checks["consistent"]:
            failed.append(f"it won only {wins}/{seasons} test seasons (needs {needed})")
        if not checks["significant"]:
            failed.append(f"after correcting for {hypotheses_tested} hypotheses it is not significant "
                          f"(adjusted p = {result['p_adjusted']:.3f})")
        text = (f"Lucky: {better} looked better than {worse} by {money(result['improvement_eur'])} on average, "
                f"but {'; '.join(failed)}.")
    elif verdict == "rejected":
        family = result.get("reverse_hypotheses_tested", hypotheses_tested)
        text = (f"Rejected: {worse} was more accurate than {better} by {money(-result['improvement_eur'])} "
                f"per prediction on average ({interval}), better in {baseline_wins}/{seasons} test seasons, and "
                f"the gap is unlikely to be chance (adjusted p = {reverse_p:.3f} across {family} hypotheses). "
                f"Takeaway: {_takeaway(result)}.")
    elif outcome == "baseline_better":
        text = (f"Not supported: {worse} was more accurate than {better} by {money(-result['improvement_eur'])} "
                f"per prediction ({interval}); {better} won {wins}/{seasons} test seasons.")
    else:
        text = (f"Inconclusive: no reliable difference between {better} and {worse} "
                f"({money(result['improvement_eur'])} on average, {interval}; won {wins}/{seasons} seasons).")
    if result.get("metric") == "mean_value_change_eur":
        text = text.replace("per prediction", "per observation").replace("was more accurate than", "gained more value than")
    return {**result, "verdict": verdict, "outcome": outcome, "explanation": text}


PREVIOUS_VALUE_FEATURES = {"previous_market_value_in_eur", "previous_value"}


def _takeaway(result: dict) -> str:
    """What a rejected hypothesis tells the user to do, in plain words."""
    baseline, challenger = result.get("baseline"), result.get("challenger")
    if isinstance(baseline, dict) and isinstance(challenger, dict) and baseline.get("model") == "previous_value":
        features = challenger.get("features") or []
        extras = [f.replace("_", " ") for f in features if f not in PREVIOUS_VALUE_FEATURES]
        if extras and len(extras) < len(features):
            if len(extras) > 3:
                listed = f"the other {len(extras)} features"
            else:
                listed = extras[0] if len(extras) == 1 else ", ".join(extras[:-1]) + " and " + extras[-1]
            return f"adding {listed} to the previous valuation made predictions worse; keep the previous valuation"
    return f"keep {result['baseline_label']}; {result['challenger_label']} made predictions worse"


def money(eur: float) -> str:
    sign = "-" if eur < 0 else ""
    eur = abs(eur)
    return f"{sign}€{eur / 1e6:.2f}m" if eur >= 1e6 else f"{sign}€{eur / 1e3:.0f}k"
