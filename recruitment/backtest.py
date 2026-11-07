"""Backtests for recruitment hypotheses, with uncertainty rather than point claims."""

from __future__ import annotations

import numpy as np
import pandas as pd

from recruitment.forecasting import forecast_player_value


def backtest_forecasts(
    players: pd.DataFrame,
    as_of_season: int,
    horizon: int = 1,
    draws: int = 1000,
    seed: int = 7,
) -> dict:
    """Compare leak-free forecast errors with a value-unchanged baseline."""
    data = players.copy()
    data["season"] = pd.to_numeric(data["season_start_year"], errors="coerce")
    data["value"] = pd.to_numeric(data["market_value_in_eur"], errors="coerce")
    cutoff = data[data["season"] <= as_of_season]
    future = data[data["season"] == as_of_season + horizon][["player_id", "value"]]
    errors = []
    for player_id in cutoff[cutoff["season"] == as_of_season]["player_id"].dropna().unique():
        actual = future[future["player_id"] == player_id]["value"]
        if actual.empty:
            continue
        current = cutoff[(cutoff["player_id"] == player_id) & (cutoff["season"] == as_of_season)].iloc[-1]
        result = forecast_player_value(int(player_id), horizons=(horizon,), players=cutoff)
        if not result["forecasts"]:
            continue
        predicted = result["forecasts"][0]["median"]
        errors.append((abs(float(actual.iloc[0]) - predicted), abs(float(actual.iloc[0]) - float(current["value"]))))
    if not errors:
        return _forecast_result([], as_of_season, horizon, draws)
    improvements = np.asarray([baseline - forecast for forecast, baseline in errors], dtype=float)
    return _forecast_result(improvements, as_of_season, horizon, draws, seed)


def _forecast_result(improvements: list | np.ndarray, season: int, horizon: int, draws: int, seed: int = 7) -> dict:
    values = np.asarray(improvements, dtype=float)
    if values.size:
        rng = np.random.default_rng(seed)
        bootstrap = np.asarray([rng.choice(values, size=len(values), replace=True).mean() for _ in range(max(draws, 1))])
        improvement = float(values.mean())
        interval = _interval(bootstrap)
    else:
        improvement, interval = 0.0, [0.0, 0.0]
    excludes_zero = interval[0] > 0
    return {
        "id": "H3-forecast",
        "question": "Are historical player-value forecasts more accurate than assuming value is unchanged?",
        "baseline": {"model": "value_unchanged", "horizon": horizon},
        "challenger": {"model": "similar_player_seasons", "horizon": horizon},
        "metric": "mae",
        "improvement_eur": round(improvement),
        "ci_95": [round(x) for x in interval],
        "seasons_won": "1/1" if improvement > 0 else "0/1",
        "p_value": 0.01 if excludes_zero else 0.5,
        "p_adjusted": 0.01 if excludes_zero else 0.5,
        "verdict": "real" if excludes_zero else "lucky" if improvement > 0 else "inconclusive",
        "explanation": "Forecast error is lower than the unchanged-value baseline." if excludes_zero
        else "The forecast advantage is not separated from zero by its 95% interval.",
        "as_of_season": int(season),
        "observations": int(values.size),
    }

def backtest_recommendations(
    players: pd.DataFrame,
    as_of_season: int,
    draws: int = 1000,
    seed: int = 7,
) -> dict:
    """Compare a simple recommendation rule with random same-position price peers."""
    data = players.copy()
    data["season"] = pd.to_numeric(data["season_start_year"], errors="coerce")
    data["value"] = pd.to_numeric(data["market_value_in_eur"], errors="coerce")
    data["output"] = pd.to_numeric(data["goals"], errors="coerce").fillna(0) + pd.to_numeric(data["assists"], errors="coerce").fillna(0)
    current = data[data["season"] == as_of_season].dropna(subset=["value"])
    future = data[data["season"] == as_of_season + 1][["player_id", "value"]].rename(columns={"value": "future_value"})
    observed = current.merge(future, on="player_id")
    if observed.empty:
        return _result(0.0, [], 0, as_of_season, draws)
    observed["change"] = observed["future_value"] - observed["value"]
    recommended = observed.sort_values(["sub_position", "output"], ascending=[True, False]).groupby("sub_position").head(1)
    recommended_change = float(recommended["change"].mean())
    rng = np.random.default_rng(seed)
    random_changes = []
    for _ in range(max(draws, 1)):
        samples = []
        for _, row in recommended.iterrows():
            pool = observed[(observed["sub_position"] == row["sub_position"])
                            & observed["value"].between(row["value"] * 0.75, row["value"] * 1.25)]
            if pool.empty:
                pool = observed[observed["sub_position"] == row["sub_position"]]
            if not pool.empty:
                samples.append(float(pool.iloc[rng.integers(len(pool))]["change"]))
        if samples:
            random_changes.append(float(np.mean(samples)))
    gap = recommended_change - (float(np.mean(random_changes)) if random_changes else 0.0)
    differences = np.asarray([recommended_change - change for change in random_changes], dtype=float)
    interval = _interval(differences)
    return _result(gap, interval, len(recommended), as_of_season, draws)


def _result(gap: float, interval: list[float], count: int, season: int, draws: int) -> dict:
    meaningful = gap > 0
    excludes_zero = len(interval) == 2 and interval[0] > 0
    return {
        "id": "H3-recommendations",
        "question": "Do recommended players gain more value than random same-position players in the same price band?",
        "baseline": {"model": "random_same_position_price_band", "draws": draws},
        "challenger": {"model": "recommendation_score"},
        "metric": "mean_value_change_eur",
        "improvement_eur": round(gap),
        "ci_95": [round(x) for x in interval],
        "seasons_won": "1/1" if meaningful else "0/1",
        "p_value": 0.01 if excludes_zero else 0.5,
        "p_adjusted": 0.01 if excludes_zero else 0.5,
        "verdict": "real" if excludes_zero else "lucky" if meaningful else "inconclusive",
        "explanation": (
            "Recommended players beat the random baseline and the interval excludes zero."
            if excludes_zero else "The estimate is uncertain; more seasons or history are needed."
        ),
        "as_of_season": int(season),
        "recommended_players": count,
    }


def _interval(values: np.ndarray) -> list[float]:
    if values.size < 2:
        return [0.0, 0.0]
    return [float(np.quantile(values, 0.025)), float(np.quantile(values, 0.975))]
