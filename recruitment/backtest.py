"""Real-or-lucky backtests of forecasts and recommendations, as research-engine results.

Each backtest replays past seasons using only what was known at the time, and
returns a raw hypothesis result in the shape Developer 2's research engine judges
(`research.hypotheses.finalize`): per-player improvements give a player-clustered
bootstrap interval and a paired permutation p-value, plus seasons won. The verdict
included here uses only this one test; the research report re-judges it with a
Holm correction across every hypothesis.

Season values are end-of-season valuations (`forecasting.season_table`), never
today's `market_value_in_eur`, so no later information leaks into a past season.
"""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd

from recruitment import config
from recruitment.forecasting import Forecaster, season_table
from recruitment.scoring import score_candidates
from research.statistics import judge, paired_bootstrap_ci, paired_permutation_p_value, seasons_needed

COL = config.COLUMNS
DEFAULT_SEASONS = (2020, 2021, 2022, 2023)
PRICE_BAND = (0.75, 1.25)  # peers cost between 75% and 125% of the recommended player


def backtest_forecasts(players: pd.DataFrame, as_of_season: int | Iterable[int] = DEFAULT_SEASONS,
                       horizon: int = 1, draws: int = 2000, seed: int = 42) -> dict:
    """R1: are similar-player forecasts more accurate than assuming value stays the same?

    For each season s, forecasts use only seasons up to s and are scored against the
    value at s + horizon. Improvement = unchanged-value error minus forecast error.
    """
    seasons = _seasons(as_of_season)
    table = season_table(players)
    actual = table.set_index(["player_id", "season"])["value"]
    rows = []
    for season in seasons:
        forecaster = Forecaster(players[pd.to_numeric(players["season_start_year"], errors="coerce") <= season],
                                from_todays_value=False)
        for player_id, current in table[table["season"] == season][["player_id", "value"]].itertuples(index=False):
            future = actual.get((player_id, season + horizon))
            if future is None:
                continue
            forecast = forecaster.forecast(int(player_id), horizons=(horizon,))
            if not forecast["forecasts"]:
                continue
            predicted = forecast["forecasts"][0]["median"]
            rows.append({"player_id": player_id, "season": season,
                         "baseline_error": abs(future - current), "challenger_error": abs(future - predicted)})
    frame = pd.DataFrame(rows, columns=["player_id", "season", "baseline_error", "challenger_error"])
    frame["improvement"] = frame["baseline_error"] - frame["challenger_error"]
    extra = {"baseline_mae": _mean(frame["baseline_error"]), "challenger_mae": _mean(frame["challenger_error"])}
    return _result(
        frame, seasons, draws, seed, extra=extra,
        id="R1-forecast",
        question=f"Do similar-player forecasts predict value {horizon} season(s) ahead more accurately "
                 "than assuming it stays the same?",
        baseline={"model": "value_unchanged", "horizon": horizon},
        challenger={"model": "similar_player_seasons", "horizon": horizon},
        baseline_label="the unchanged-value baseline",
        challenger_label="similar-player forecasts",
        metric="mae",
    )


def backtest_recommendations(players: pd.DataFrame, as_of_season: int | Iterable[int] = DEFAULT_SEASONS,
                             top_n: int = 5, draws: int = 2000, seed: int = 42) -> dict:
    """R2: do recommended players gain more value than same-position players at a similar price?

    For each season s, the engine's suitability score (with forecast growth from
    seasons up to s) picks the top `top_n` per position. Each pick's value change
    to s + 1 is compared with the average change of same-position peers priced
    within PRICE_BAND, which is what picking at random would gain on average.
    """
    seasons = _seasons(as_of_season)
    table = season_table(players)
    future = table.assign(season=table["season"] - 1).set_index(["player_id", "season"])["value"]
    rows = []
    for season in seasons:
        pool = _season_pool(players, table, season)
        pool["change"] = [future.get((pid, season), np.nan) - value
                          for pid, value in zip(pool["player_id"], pool["value"])]
        pool = pool.dropna(subset=["change"])
        if pool.empty:
            continue
        forecaster = Forecaster(players[pd.to_numeric(players["season_start_year"], errors="coerce") <= season],
                                from_todays_value=False)
        for position, group in pool.groupby(COL["position"]):
            for pick in _top_picks(group, forecaster, top_n).itertuples(index=False):
                peers = group[(group["player_id"] != pick.player_id)
                              & group["value"].between(pick.value * PRICE_BAND[0], pick.value * PRICE_BAND[1])]
                if peers.empty:
                    continue
                rows.append({"player_id": pick.player_id, "season": season,
                             "improvement": pick.change - float(peers["change"].mean())})
    frame = pd.DataFrame(rows, columns=["player_id", "season", "improvement"])
    return _result(
        frame, seasons, draws, seed,
        id="R2-recommendations",
        question="Do recommended players gain more value over the next season than same-position "
                 "players at a similar price?",
        baseline={"model": "same_position_price_peers", "price_band": list(PRICE_BAND)},
        challenger={"model": "recommendation_score", "top_n_per_position": top_n},
        baseline_label="same-position price peers",
        challenger_label="recommended players",
        metric="mean_value_change_eur",
    )


def _season_pool(players: pd.DataFrame, table: pd.DataFrame, season: int) -> pd.DataFrame:
    """Players' rows at `season`, priced at that season's value instead of today's."""
    rows = players[pd.to_numeric(players[COL["season"]], errors="coerce") == season].copy()
    rows["player_id"] = pd.to_numeric(rows[COL["player_id"]], errors="coerce")
    values = table[table["season"] == season][["player_id", "value"]]
    rows = rows.drop(columns=[c for c in ("value",) if c in rows]).merge(values, on="player_id")
    rows[COL["market_value"]] = rows["value"]
    for name in ("age", "minutes_played", "goals", "assists"):
        rows[COL[name]] = pd.to_numeric(rows[COL[name]], errors="coerce")
    return rows.dropna(subset=[COL["age"], COL["minutes_played"]]).drop_duplicates("player_id")


def _top_picks(group: pd.DataFrame, forecaster: Forecaster, top_n: int) -> pd.DataFrame:
    growth = []
    for pid, value in zip(group["player_id"], group["value"]):
        forecast = forecaster.forecast(int(pid), horizons=(1,))
        growth.append((forecast["forecasts"][0]["median"] / max(value, 1.0) - 1) * 100
                      if forecast["forecasts"] else 0.0)
    candidates = group.assign(predicted_value=group["value"], forecast_growth_pct=np.clip(growth, -100, 100))
    scored = score_candidates(candidates, {"position": group[COL["position"]].iloc[0]}, reference=group)
    return scored.nlargest(top_n, "suitability_score")


def _result(frame: pd.DataFrame, seasons: list[int], draws: int, seed: int, extra: dict | None = None,
            **identity) -> dict:
    """Raw research result (pre-Holm) plus a single-test verdict."""
    per_season = {_label(s): {"improvement_eur": _mean(part["improvement"]), "rows": int(len(part))}
                  for s, part in frame.groupby("season")}
    tested = len(seasons)
    wins = sum(1 for item in per_season.values() if item["improvement_eur"] > 0)
    if frame.empty:
        improvement, interval, p_value = 0.0, (0.0, 0.0), 1.0
    else:
        values, players = frame["improvement"].to_numpy(dtype=float), frame["player_id"].to_numpy()
        improvement = float(values.mean())
        interval = paired_bootstrap_ci(values, players, samples=max(draws, 1), seed=seed)
        p_value = paired_permutation_p_value(values, players, permutations=max(draws, 1), seed=seed)
    result = {
        **identity, **(extra or {}),
        "submitted_by": "recruitment",
        "improvement_eur": improvement,
        "ci_95": [float(interval[0]), float(interval[1])],
        "p_value": float(p_value),
        "p_adjusted": float(p_value),
        "seasons_won": f"{wins}/{tested}",
        "seasons_won_count": wins,
        "test_seasons_count": tested,
        "seasons_needed": seasons_needed(tested),
        "per_season": per_season,
        "rows": int(len(frame)),
        "players": int(frame["player_id"].nunique()),
        "as_of_seasons": [_label(s) for s in seasons],
        "p_value_method": f"One-sided paired permutation grouped by player, {max(draws, 1)} draws, seed {seed}",
        "note": "Verdict uses this test alone; the research report re-judges it with the Holm correction.",
    }
    return judge(result, hypotheses_tested=1)


def _seasons(as_of: int | Iterable[int]) -> list[int]:
    return [int(as_of)] if isinstance(as_of, (int, np.integer)) else sorted(int(s) for s in as_of)


def _label(season) -> str:
    start = int(season)
    return f"{start}/{str(start + 1)[-2:]}"


def _mean(values: pd.Series) -> float:
    return float(values.mean()) if len(values) else 0.0


REPORT_PATH = config.REPO_ROOT / "recruitment" / "reports" / "backtests.json"
EXTERNAL_FIELDS = ("id", "question", "metric", "baseline_label", "challenger_label",
                   "improvement_eur", "ci_95", "p_value", "p_value_method")


def external_result(result: dict) -> dict:
    """A backtest result in exactly the shape `research.run.record_external_result` accepts.

    Seasons without observations are left out; the research engine needs at least three.
    """
    per_season = [{"season": season, "improvement_eur": item["improvement_eur"], "observations": item["rows"]}
                  for season, item in result["per_season"].items() if item["rows"] > 0]
    return {**{field: result[field] for field in EXTERNAL_FIELDS}, "per_season": per_season}


def record_backtests(results: list[dict]) -> list[dict]:
    """Add the results to the research report, which re-applies Holm across every hypothesis.

    Returns the judged results. Needs an existing report (`python -m research.run`).
    """
    from research.run import record_external_result

    return [record_external_result(external_result(result)) for result in results]


def run_backtests(players: pd.DataFrame | None = None) -> list[dict]:
    """Both backtests on the full dataset (about 30s), for the research report."""
    from recruitment.data import load_players

    players = load_players() if players is None else players
    return [backtest_forecasts(players), backtest_recommendations(players)]


def main() -> None:
    """`python -m recruitment.backtest` writes recruitment/reports/backtests.json and adds
    R1 and R2 to research/reports/latest.json."""
    import json

    results = run_backtests()
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(results, indent=2) + "\n")
    print(f"Wrote {REPORT_PATH.relative_to(config.REPO_ROOT)}")
    for judged in record_backtests(results):
        print(f"{judged['id']}: {judged['explanation']}")
    print("Added R1 and R2 to research/reports/latest.json")


if __name__ == "__main__":
    main()
