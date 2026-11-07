"""Leak-free player value forecasts built from historical player-seasons.

A forecast looks at players in the same position who, at some past season, had a
similar age, value, value trend and output, then applies what actually happened
to their value 1-3 seasons later. Only outcomes observed by the forecast season
are used.

`Forecaster` prepares a player table once so many forecasts are cheap;
`forecast_player_value` is the one-off convenience wrapper.
"""

from __future__ import annotations

import pandas as pd

from recruitment import config
from recruitment.data import load_players

MAX_COMPARABLES = 40
SEASON_VALUE = "historical_market_value_in_eur"  # valuation at the end of each season
REQUIRED = {"player_id", "season_start_year", "sub_position", "age_at_season_start",
            "market_value_in_eur", "minutes_played", "goals", "assists"}
# Distance scales: how big a difference counts as "one unit" of dissimilarity.
AGE_SCALE, PERFORMANCE_SCALE = 3.0, 0.5
VALUE_SCALE, VALUE_CHANGE_SCALE = 0.5, 0.25  # as shares of the target's value


def forecast_player_value(
    player_id: int,
    horizons: tuple[int, ...] = (1, 2, 3),
    players: pd.DataFrame | None = None,
) -> dict:
    """Forecast a player's value 1-3 seasons ahead from similar historical player-seasons.

    Raises ValueError for an unknown player. Players with no recent season get
    `status: "insufficient_data"` and no forecasts.
    """
    return Forecaster(load_players() if players is None else players).forecast(player_id, horizons)


class Forecaster:
    """Forecasts for one player table, preparing it and its comparable pairs only once."""

    def __init__(self, players: pd.DataFrame, from_todays_value: bool = True):
        """`from_todays_value`: start forecasts from `market_value_in_eur` (today's value, as
        `/players/{id}` shows). Backtests pass False to start from the season's own value,
        since today's value is future information for a past season."""
        self.seasons = season_table(players)
        self.newest_season = int(self.seasons["season"].max()) if not self.seasons.empty else None
        self.from_todays_value = from_todays_value
        self._pairs: dict[int, pd.DataFrame] = {}

    def latest(self, player_id: int) -> pd.Series:
        """The player's latest season row, valued at the forecast's starting value.

        Raises ValueError if the player is unknown.
        """
        rows = self.seasons[self.seasons["player_id"] == player_id]
        if rows.empty:
            raise ValueError(f"Unknown player {player_id}")
        row = rows.iloc[-1].copy()
        if self.from_todays_value and pd.notna(row["todays_value"]):
            row["value"] = row["todays_value"]
        return row

    def is_active(self, row: pd.Series) -> bool:
        return int(row["season"]) > self.newest_season - config.RECENT_SEASONS

    def forecast(self, player_id: int, horizons: tuple[int, ...] = (1, 2, 3)) -> dict:
        target = self.latest(player_id)
        if not self.is_active(target):
            return _insufficient(int(player_id), int(target["value"]),
                                 f"Latest season in the data is {_season_label(target['season'])}; "
                                 "no forecast is made for players without a recent season")
        return self.forecast_profile(target, horizons, player_id=int(player_id))

    def forecast_profile(self, target: pd.Series | dict, horizons: tuple[int, ...] = (1, 2, 3),
                         player_id: int | str = "custom") -> dict:
        """Forecast for any profile with position, age, value, performance and season.

        Missing `value_change`, `performance_change` or `season` are treated as no
        change and the newest season in the data.
        """
        target = pd.Series({"value_change": 0.0, "performance_change": 0.0,
                            "season": self.newest_season, "player_id": None, **dict(target)})
        current_value = int(target["value"])
        forecasts, counts, evidence = [], [], []
        for horizon in horizons:
            neighbours = self._neighbours(target, int(horizon))
            if neighbours.empty:
                evidence.append(f"No comparable players were observed {horizon} seasons ahead, so no forecast is given")
                continue
            counts.append(len(neighbours))
            deltas = neighbours["future_value"] - neighbours["value"]
            low, median, high = (current_value + float(deltas.quantile(q)) for q in (0.10, 0.50, 0.90))
            forecasts.append({"seasons_ahead": int(horizon), "median": _money(median),
                              "low": _money(low), "high": _money(high)})

        comparable_count = max(counts, default=0)
        confidence = "high" if comparable_count >= 20 else "medium" if comparable_count >= 5 else "low"
        age = int(target["age"])
        evidence.insert(0, f"{comparable_count} similar {target['position']}s aged {max(0, age - 1)}-{age + 1} "
                           f"valued around {_money(current_value)}; realised changes are used for each horizon")
        if comparable_count < 5:
            evidence.append("History is thin, so confidence is reduced and the interval is wider")
        return {"player_id": player_id, "current_value": current_value, "currency": config.CURRENCY,
                "status": "ok", "forecasts": forecasts, "comparables": comparable_count,
                "confidence": confidence, "evidence": evidence}

    def _neighbours(self, target: pd.Series, horizon: int) -> pd.DataFrame:
        """The most similar same-position player-seasons whose outcome was known by the target season."""
        pairs = self._pairs_for(horizon)
        pairs = pairs[(pairs["position"] == target["position"])
                      & (pairs["player_id"] != target["player_id"])
                      & (pairs["future_season"] <= target["season"])]
        if pairs.empty:
            return pairs
        value = max(float(target["value"]), 1.0)
        distance = (((pairs["age"] - float(target["age"])) / AGE_SCALE) ** 2
                    + ((pairs["value"] - value) / (value * VALUE_SCALE)) ** 2
                    + ((pairs["value_change"] - float(target["value_change"])) / (value * VALUE_CHANGE_SCALE)) ** 2
                    + ((pairs["performance"] - float(target["performance"])) / PERFORMANCE_SCALE) ** 2
                    + ((pairs["performance_change"] - float(target["performance_change"])) / PERFORMANCE_SCALE) ** 2)
        return pairs.assign(_distance=distance).nsmallest(MAX_COMPARABLES, "_distance")

    def _pairs_for(self, horizon: int) -> pd.DataFrame:
        """Every (season, season + horizon) pair of one player's values, built once per horizon."""
        if horizon not in self._pairs:
            future = self.seasons[["player_id", "season", "value"]].rename(
                columns={"season": "future_season", "value": "future_value"})
            self._pairs[horizon] = (self.seasons.assign(future_season=self.seasons["season"] + horizon)
                                    .merge(future, on=["player_id", "future_season"], how="inner"))
        return self._pairs[horizon]


def season_table(players: pd.DataFrame) -> pd.DataFrame:
    """One row per player-season with value, age, output per 90 and their changes.

    `value` is the valuation at the end of that season (`historical_market_value_in_eur`)
    when the table has it, else `market_value_in_eur` (sample fixtures). Rows without
    a value are dropped rather than filled, so no later valuation leaks in.
    `todays_value` is the player's current `market_value_in_eur`, used only as a live
    forecast's starting point, never for comparables.
    """
    missing = REQUIRED - set(players.columns)
    if missing:
        raise ValueError(f"Missing forecasting columns: {', '.join(sorted(missing))}")
    value_column = SEASON_VALUE if SEASON_VALUE in players else "market_value_in_eur"
    minutes = pd.to_numeric(players["minutes_played"], errors="coerce").clip(lower=1)
    output = pd.to_numeric(players["goals"], errors="coerce") + pd.to_numeric(players["assists"], errors="coerce")
    table = pd.DataFrame({
        "player_id": pd.to_numeric(players["player_id"], errors="coerce"),
        "season": pd.to_numeric(players["season_start_year"], errors="coerce"),
        "position": players["sub_position"],
        "age": pd.to_numeric(players["age_at_season_start"], errors="coerce"),
        "value": pd.to_numeric(players[value_column], errors="coerce"),
        "todays_value": pd.to_numeric(players["market_value_in_eur"], errors="coerce"),
        "performance": (output / minutes * 90).fillna(0),
    }).dropna(subset=["player_id", "season", "age", "value", "position"])
    table = (table.astype({"position": str})
             .sort_values(["player_id", "season"])
             .drop_duplicates(["player_id", "season"], keep="last")
             .reset_index(drop=True))
    by_player = table.groupby("player_id")
    table["value_change"] = by_player["value"].diff().fillna(0)
    table["performance_change"] = by_player["performance"].diff().fillna(0)
    return table


def _insufficient(player_id: int | str, current_value: int, reason: str) -> dict:
    return {"player_id": player_id, "current_value": current_value, "currency": config.CURRENCY,
            "status": "insufficient_data", "forecasts": [], "comparables": 0,
            "confidence": "low", "evidence": [reason]}


def _season_label(season) -> str:
    start = int(season)
    return f"{start}/{str(start + 1)[-2:]}"


def _money(value: float) -> int:
    return max(0, int(round(value / 100_000.0) * 100_000))
