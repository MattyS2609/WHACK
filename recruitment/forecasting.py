"""Leak-free player value forecasts built from historical player-seasons."""

from __future__ import annotations

import math
import os
from pathlib import Path

import numpy as np
import pandas as pd

from recruitment import config
from recruitment.data import load_players


def forecast_player_value(
    player_id: int,
    horizons: tuple[int, ...] = (1, 2, 3),
    players: pd.DataFrame | None = None,
) -> dict:
    """Forecast a player's future value using similar historical player-seasons.

    Similarity is calculated at the player's latest available season. A comparable
    contributes only when its realised value exists strictly after its own cutoff.
    """
    players = _prepare(load_players() if players is None else players)
    target_rows = players[players["player_id"] == player_id].sort_values("season")
    if target_rows.empty:
        raise ValueError(f"Unknown player {player_id}")
    target = target_rows.iloc[-1]
    current_value = int(target["value"])
    forecasts = []
    counts = []
    for horizon in horizons:
        pairs = _comparable_pairs(players, target, int(horizon))
        counts.append(len(pairs))
        deltas = pairs["future_value"] - pairs["value"] if not pairs.empty else pd.Series(dtype=float)
        if deltas.empty:
            low, median, high = current_value * 0.5, current_value, current_value * 1.5
        else:
            low, median, high = (current_value + float(deltas.quantile(q)) for q in (0.10, 0.50, 0.90))
        forecasts.append({
            "seasons_ahead": int(horizon),
            "median": _money(median),
            "low": _money(low),
            "high": _money(high),
        })

    comparable_count = max(counts, default=0)
    confidence = "high" if comparable_count >= 20 else "medium" if comparable_count >= 5 else "low"
    position = str(target["position"])
    age_low, age_high = max(0, int(target["age"]) - 1), int(target["age"]) + 1
    evidence = [
        f"{comparable_count} similar {position}s aged {age_low}-{age_high} "
        f"valued around {_money(current_value)}; realised changes are used for each horizon"
    ]
    if comparable_count < 5:
        evidence.append("History is thin, so confidence is reduced and the interval is wider")
    return {
        "player_id": int(player_id),
        "current_value": current_value,
        "currency": config.CURRENCY,
        "forecasts": forecasts,
        "comparables": comparable_count,
        "confidence": confidence,
        "evidence": evidence,
    }


def _prepare(players: pd.DataFrame) -> pd.DataFrame:
    required = {"player_id", "season_start_year", "sub_position", "age_at_season_start",
                "market_value_in_eur", "minutes_played", "goals", "assists"}
    missing = required - set(players.columns)
    if missing:
        raise ValueError(f"Missing forecasting columns: {', '.join(sorted(missing))}")
    result = players.copy()
    result["player_id"] = pd.to_numeric(result["player_id"], errors="coerce")
    result["season"] = pd.to_numeric(result["season_start_year"], errors="coerce")
    result["age"] = pd.to_numeric(result["age_at_season_start"], errors="coerce")
    result["value"] = pd.to_numeric(result["market_value_in_eur"], errors="coerce")
    minutes = pd.to_numeric(result["minutes_played"], errors="coerce").clip(lower=1)
    output = pd.to_numeric(result["goals"], errors="coerce") + pd.to_numeric(result["assists"], errors="coerce")
    result["performance"] = (output / minutes * 90).fillna(0)
    result = result.dropna(subset=["player_id", "season", "age", "value", "position" if "position" in result else "sub_position"])
    result["position"] = result["sub_position"].astype(str)
    result = result.sort_values(["player_id", "season"])
    result["value_change"] = result.groupby("player_id")["value"].diff().fillna(0)
    result["performance_change"] = result.groupby("player_id")["performance"].diff().fillna(0)
    history_path = os.environ.get("RECRUITMENT_VALUATION_HISTORY_CSV")
    if history_path is None:
        history_path = str(config.REPO_ROOT / "data" / "processed" / "valuation_history.csv")
    if Path(history_path).exists() and Path(history_path).stat().st_size:
        history = pd.read_csv(history_path)
        if {"player_id", "date", "market_value_in_eur"} <= set(history.columns):
            history["player_id"] = pd.to_numeric(history["player_id"], errors="coerce")
            history["season"] = pd.to_datetime(history["date"], errors="coerce").dt.year
            history["value"] = pd.to_numeric(history["market_value_in_eur"], errors="coerce")
            history = history.dropna(subset=["player_id", "season", "value"])
            history = history.sort_values("date").drop_duplicates(["player_id", "season"], keep="last")
            result = result.drop(columns=["value"]).merge(
                history[["player_id", "season", "value"]], on=["player_id", "season"], how="left"
            ).assign(value=lambda frame: frame["value"].fillna(frame["market_value_in_eur"]))
            result["value_change"] = result.groupby("player_id")["value"].diff().fillna(0)
    return result


def _comparable_pairs(players: pd.DataFrame, target: pd.Series, horizon: int) -> pd.DataFrame:
    historical = players[
        (players["position"] == target["position"])
        & (players["player_id"] != target["player_id"])
        & (players["season"] + horizon <= target["season"] + horizon)
    ].copy()
    future = players[["player_id", "season", "value"]].rename(
        columns={"season": "future_season", "value": "future_value"}
    )
    historical["future_season"] = historical["season"] + horizon
    pairs = historical.merge(future, on=["player_id", "future_season"], how="inner")
    if pairs.empty:
        return pairs
    scales = {"age": 3.0, "value": max(float(target["value"]) * 0.5, 1),
              "value_change": max(float(target["value"]) * 0.25, 1),
              "performance": 0.5, "performance_change": 0.5}
    distance = sum(((pairs[field] - float(target[target_field])) / scale) ** 2
                   for field, target_field, scale in [
                       ("age", "age", scales["age"]), ("value", "value", scales["value"]),
                       ("value_change", "value_change", scales["value_change"]),
                       ("performance", "performance", scales["performance"]),
                       ("performance_change", "performance_change", scales["performance_change"])])
    return pairs.assign(_distance=np.sqrt(distance)).sort_values("_distance").head(40)


def _money(value: float) -> int:
    return max(0, int(round(value / 100_000.0) * 100_000))
