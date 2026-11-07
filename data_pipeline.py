"""Build the shared player-season dataset from Transfermarkt CSV tables."""
from __future__ import annotations

import argparse
import gzip
import io
import urllib.request
from pathlib import Path
from typing import Iterable

import pandas as pd

DATA_BASE_URL = "https://pub-e682421888d945d684bcae889b0ec20.r2.dev/data"
TABLES = ("players", "appearances", "player_valuations", "transfers")


def _source_path(raw_dir: Path, table: str) -> Path:
    plain = raw_dir / f"{table}.csv"
    compressed = raw_dir / f"{table}.csv.gz"
    if plain.exists():
        return plain
    if compressed.exists():
        return compressed
    raise FileNotFoundError(
        f"Missing {table}.csv or {table}.csv.gz in {raw_dir}. Run with --download first."
    )


def download_tables(raw_dir: Path, tables: Iterable[str] = TABLES) -> None:
    """Download compressed source tables into raw_dir."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    for table in tables:
        destination = raw_dir / f"{table}.csv.gz"
        request = urllib.request.Request(
            f"{DATA_BASE_URL}/{table}.csv.gz",
            headers={"User-Agent": "whack-data-pipeline/1.0"},
        )
        with urllib.request.urlopen(request) as response, destination.open("wb") as output:
            output.write(response.read())


def read_table(raw_dir: Path, table: str) -> pd.DataFrame:
    """Read one source table, supporting both csv and csv.gz files."""
    path = _source_path(raw_dir, table)
    if path.suffix == ".gz":
        with gzip.open(path, "rb") as source:
            return pd.read_csv(io.BytesIO(source.read()), low_memory=False)
    return pd.read_csv(path, low_memory=False)


def _require_columns(frame: pd.DataFrame, table: str, columns: Iterable[str]) -> None:
    missing = sorted(set(columns) - set(frame.columns))
    if missing:
        raise ValueError(f"{table} is missing required columns: {', '.join(missing)}")


def _clean_id(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").astype("Int64")


def _season(dates: pd.Series) -> pd.Series:
    dates = pd.to_datetime(dates, errors="coerce")
    start_year = dates.dt.year.where(dates.dt.month >= 7, dates.dt.year - 1)
    return start_year.map(
        lambda year: f"{int(year)}/{str(int(year) + 1)[-2:]}"
        if pd.notna(year)
        else pd.NA
    )


def _season_end(seasons: pd.Series) -> pd.Series:
    years = pd.to_numeric(seasons.str[:4], errors="coerce")
    return pd.to_datetime(
        years.add(1).astype("Int64").astype(str) + "-06-30", errors="coerce"
    )


def _clean_players(players: pd.DataFrame) -> pd.DataFrame:
    _require_columns(players, "players", ("player_id", "name", "position"))
    players = players.copy()
    players["player_id"] = _clean_id(players["player_id"])
    players = players.dropna(subset=["player_id"]).drop_duplicates("player_id")
    players["date_of_birth"] = pd.to_datetime(
        players.get("date_of_birth"), errors="coerce"
    )
    keep = [
        "player_id", "name", "position", "sub_position", "foot", "height_in_cm",
        "country_of_citizenship", "current_club_id", "current_club_name",
        "date_of_birth", "market_value_in_eur", "highest_market_value_in_eur",
    ]
    for column in keep:
        if column not in players:
            players[column] = pd.NA
    return players[keep]


def _aggregate_appearances(appearances: pd.DataFrame) -> pd.DataFrame:
    required = ("player_id", "date", "minutes_played", "goals", "assists")
    _require_columns(appearances, "appearances", required)
    appearances = appearances.copy()
    appearances["player_id"] = _clean_id(appearances["player_id"])
    appearances["date"] = pd.to_datetime(appearances["date"], errors="coerce")
    numeric = ["minutes_played", "goals", "assists", "yellow_cards", "red_cards"]
    for column in numeric:
        appearances[column] = pd.to_numeric(
            appearances.get(column, 0), errors="coerce"
        ).fillna(0)
    appearances["season"] = _season(appearances["date"])
    appearances = appearances.dropna(subset=["player_id", "season"])
    grouped = appearances.groupby(["player_id", "season"], as_index=False)[numeric].sum()
    grouped["goals_per_90"] = (
        grouped["goals"] / grouped["minutes_played"] * 90
    ).where(grouped["minutes_played"] > 0)
    grouped["assists_per_90"] = (
        grouped["assists"] / grouped["minutes_played"] * 90
    ).where(grouped["minutes_played"] > 0)
    grouped["progressive_passes_per_90"] = pd.NA
    return grouped


def _historical_values(values: pd.DataFrame, seasons: pd.DataFrame) -> pd.DataFrame:
    _require_columns(
        values, "player_valuations", ("player_id", "date", "market_value_in_eur")
    )
    values = values.copy()
    values["player_id"] = _clean_id(values["player_id"])
    values["date"] = pd.to_datetime(values["date"], errors="coerce")
    values["market_value_in_eur"] = pd.to_numeric(
        values["market_value_in_eur"], errors="coerce"
    )
    values = values.dropna(subset=["player_id", "date", "market_value_in_eur"])
    values = values.sort_values(["player_id", "date"])
    requested = seasons[["player_id", "season"]].drop_duplicates().copy()
    requested["season_end"] = _season_end(requested["season"])
    requested = requested.sort_values(["player_id", "season_end"])
    aligned = pd.merge_asof(
        requested,
        values[["player_id", "date", "market_value_in_eur"]],
        left_on="season_end",
        right_on="date",
        by="player_id",
        direction="backward",
    ).drop(columns=["season_end", "date"])
    return aligned.rename(
        columns={"market_value_in_eur": "historical_market_value_in_eur"}
    )


def build_dataset(
    raw_dir: Path = Path("data/raw"),
    output: Path = Path("data/cleaned_players.csv"),
) -> pd.DataFrame:
    """Build and write one row per player-season, returning the resulting frame."""
    players = _clean_players(read_table(raw_dir, "players"))
    performance = _aggregate_appearances(read_table(raw_dir, "appearances"))
    values = _historical_values(read_table(raw_dir, "player_valuations"), performance)
    result = performance.merge(
        players, on="player_id", how="left", validate="many_to_one"
    )
    result = result.merge(
        values, on=["player_id", "season"], how="left", validate="one_to_one"
    )
    result["season_start_year"] = pd.to_numeric(
        result["season"].str[:4], errors="coerce"
    ).astype("Int64")
    result["age_at_season_start"] = (
        result["season_start_year"]
        - pd.to_datetime(result["date_of_birth"], errors="coerce").dt.year
    ).astype("Int64")
    result = result.sort_values(["season_start_year", "player_id"]).reset_index(drop=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(output, index=False)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--download", action="store_true", help="download source tables before building"
    )
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--output", type=Path, default=Path("data/cleaned_players.csv"))
    args = parser.parse_args()
    if args.download:
        download_tables(args.raw_dir)
    dataset = build_dataset(args.raw_dir, args.output)
    print(f"Wrote {len(dataset):,} player-season rows to {args.output}")


if __name__ == "__main__":
    main()
