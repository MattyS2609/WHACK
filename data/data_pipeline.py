"""Build the shared player-season dataset from Transfermarkt CSV tables."""
from __future__ import annotations

import argparse
import gzip
import io
import json
import numpy as np
import re
import tempfile
import urllib.request
from pathlib import Path
from typing import Iterable
from zipfile import ZipFile

import pandas as pd

if __package__:
    from .contracts import CONTEXT_COMPETITIONS, DOMESTIC_LEAGUES, VALUATION_FEATURES, VALUATION_TARGET, CURRENCY
else:  # Support the existing direct-script command.
    from contracts import CONTEXT_COMPETITIONS, DOMESTIC_LEAGUES, VALUATION_FEATURES, VALUATION_TARGET, CURRENCY

# Published archive host from the upstream README; keep its complete account ID.
DATA_BASE_URL = "https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data"
ARCHIVE_URL = f"{DATA_BASE_URL}/transfermarkt-datasets.zip"
TABLES = (
    "competitions", "clubs", "players", "games", "appearances",
    "player_valuations", "club_games", "game_events", "game_lineups",
    "transfers", "countries", "national_teams",
)
ALLOWED_COMPETITIONS = set(DOMESTIC_LEAGUES) | set(CONTEXT_COMPETITIONS)
KNOCKOUT_COMPETITIONS = {"FIWC", "EURO"}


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
    """Download selected compressed source tables from the public archive."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    tables = tuple(tables)
    with tempfile.NamedTemporaryFile(suffix=".zip") as archive:
        start = 0
        chunk_size = 1024 * 1024
        total = None
        while total is None or start < total:
            end = start + chunk_size - 1
            request = urllib.request.Request(
                ARCHIVE_URL,
                headers={
                    "Range": f"bytes={start}-{end}",
                    "User-Agent": "whack-data-pipeline/1.0",
                },
            )
            with urllib.request.urlopen(request, timeout=60) as response:
                content_range = response.headers.get("Content-Range", "")
                # Reject repeated/wrong chunks instead of silently corrupting the ZIP.
                match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", content_range)
                if match:
                    first, last, advertised_total = map(int, match.groups())
                    if first != start or last < first or last >= advertised_total:
                        raise RuntimeError(f"Unexpected Content-Range: {content_range}")
                    if total is not None and total != advertised_total:
                        raise RuntimeError("Archive size changed during download")
                    total = advertised_total
                chunk = response.read()
                if match and len(chunk) != last - first + 1:
                    raise RuntimeError("Archive chunk length does not match Content-Range")
                if not content_range:
                    if start != 0:
                        raise RuntimeError("Server ignored a subsequent range request")
                    total = len(chunk)  # Server returned the whole archive.
                elif not match:
                    raise RuntimeError(f"Invalid Content-Range: {content_range}")
            if not chunk:
                raise RuntimeError("The upstream archive returned an empty response.")
            archive.write(chunk)
            start += len(chunk)
        archive.flush()
        with ZipFile(archive.name) as source:
            available = {Path(name).name: name for name in source.namelist()}
            for table in tables:
                member = f"{table}.csv.gz"
                if member not in available:
                    raise FileNotFoundError(f"{member} is not present in the upstream archive")
                (raw_dir / member).write_bytes(source.read(available[member]))


def read_table(raw_dir: Path, table: str) -> pd.DataFrame:
    """Read one source table, supporting both csv and csv.gz files."""
    path = _source_path(raw_dir, table)
    if path.suffix == ".gz":
        with gzip.open(path, "rb") as source:
            return pd.read_csv(io.BytesIO(source.read()), low_memory=False)
    return pd.read_csv(path, low_memory=False)


def _read_optional_table(raw_dir: Path, table: str, columns: Iterable[str]) -> pd.DataFrame:
    """Read an optional upstream table, returning a typed empty frame for small fixtures."""
    try:
        return read_table(raw_dir, table)
    except FileNotFoundError:
        return pd.DataFrame(columns=list(columns))


def _require_columns(frame: pd.DataFrame, table: str, columns: Iterable[str]) -> None:
    missing = sorted(set(columns) - set(frame.columns))
    if missing:
        raise ValueError(f"{table} is missing required columns: {', '.join(missing)}")


def _clean_id(series: pd.Series) -> pd.Series:
    numeric = pd.to_numeric(series, errors="coerce")
    return numeric.where(np.isfinite(numeric) & numeric.gt(0) & numeric.mod(1).eq(0)).astype("Int64")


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


def _filter_appearances(appearances: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    """Keep requested competitions and only post-R16 FIWC/EURO matches."""
    _require_columns(appearances, "appearances", ("game_id", "player_id"))
    _require_columns(games, "games", ("game_id", "competition_id", "round"))
    appearances = appearances.copy()
    games = games.copy()
    for frame, columns in [(appearances, ["game_id", "player_id"]), (games, ["game_id"])]:
        for column in columns:
            frame[column] = _clean_id(frame[column])
    appearances = appearances.dropna(subset=["game_id", "player_id"]).drop_duplicates()
    games = games.dropna(subset=["game_id"])
    games = games[["game_id", "competition_id", "round"]].drop_duplicates()
    if games.duplicated("game_id").any():
        raise ValueError("Conflicting games with the same game_id")
    if appearances.duplicated(["game_id", "player_id"]).any():
        raise ValueError("Conflicting appearances for the same player/game")
    appearance_columns = [
        column for column in appearances.columns if column not in {"competition_id", "round"}
    ]
    filtered = appearances[appearance_columns].merge(
        games, on="game_id", how="inner", validate="many_to_one"
    )
    filtered["competition_id"] = filtered["competition_id"].astype("string").str.upper()
    filtered["round_normalized"] = filtered["round"].astype("string").str.lower().str.strip()
    is_allowed = filtered["competition_id"].isin(ALLOWED_COMPETITIONS)
    is_post_round_of_16 = (
        ~filtered["competition_id"].isin(KNOCKOUT_COMPETITIONS)
        | filtered["round_normalized"].str.fullmatch(
            r"(?:quarter[- ]?finals?|semi[- ]?finals?|finals?|1/4[- ]finals?|1/2[- ]finals?)", na=False
        )
    )
    return filtered.loc[is_allowed & is_post_round_of_16].drop(
        columns=["round_normalized"]
    )


def _season_clubs(appearances: pd.DataFrame, clubs: pd.DataFrame) -> pd.DataFrame:
    """Assign the club with the most filtered appearances to each player-season."""
    required = ("player_id", "player_club_id", "date", "competition_id")
    _require_columns(appearances, "filtered appearances", required)
    rows = appearances.copy()
    rows["player_id"] = _clean_id(rows["player_id"])
    rows["player_club_id"] = _clean_id(rows["player_club_id"])
    rows["date"] = pd.to_datetime(rows["date"], errors="coerce")
    rows = rows.dropna(subset=["player_id", "player_club_id", "date"])
    rows["season"] = _season(rows["date"])
    counts = (
        rows.groupby(["player_id", "season", "player_club_id"], as_index=False)
        .size()
        .rename(columns={"player_club_id": "club_id_at_season", "size": "appearance_count"})
        .sort_values(["player_id", "season", "appearance_count", "club_id_at_season"],
                     ascending=[True, True, False, True])
        .drop_duplicates(["player_id", "season"])
    )
    clubs = clubs.copy()
    if clubs.empty:
        counts["club_name_at_season"] = pd.NA
        counts["league"] = pd.NA
        return counts[["player_id", "season", "club_id_at_season",
                       "club_name_at_season", "league"]]
    _require_columns(clubs, "clubs", ("club_id", "name", "domestic_competition_id"))
    clubs["club_id"] = _clean_id(clubs["club_id"])
    clubs = clubs.dropna(subset=["club_id"]).drop_duplicates("club_id")
    counts = counts.merge(
        clubs[["club_id", "name", "domestic_competition_id"]],
        left_on="club_id_at_season", right_on="club_id", how="left",
        validate="many_to_one",
    )
    counts = counts.rename(columns={
        "name": "club_name_at_season", "domestic_competition_id": "league"
    })
    return counts[["player_id", "season", "club_id_at_season",
                   "club_name_at_season", "league"]]


def _clean_valuation_history(values: pd.DataFrame) -> pd.DataFrame:
    """Return every valid valuation observation with its source club ID."""
    _require_columns(values, "player_valuations",
                     ("player_id", "date", "market_value_in_eur"))
    club_column = "current_club_id" if "current_club_id" in values else None
    history = values[["player_id", "date", "market_value_in_eur"]].copy()
    history["player_id"] = _clean_id(history["player_id"])
    history["date"] = pd.to_datetime(history["date"], errors="coerce")
    history["market_value_in_eur"] = pd.to_numeric(
        history["market_value_in_eur"], errors="coerce"
    )
    history["club_id"] = (
        _clean_id(values[club_column]) if club_column else pd.Series(pd.NA, index=values.index, dtype="Int64")
    )
    history = history.dropna(subset=["player_id", "date", "market_value_in_eur"])
    history = history[
        np.isfinite(history["market_value_in_eur"])
        & history["market_value_in_eur"].ge(0)
    ].drop_duplicates()
    if history.duplicated(["player_id", "date"]).any():
        raise ValueError("Conflicting valuations for the same player/date")
    return history.sort_values(["player_id", "date"])[
        ["player_id", "date", "market_value_in_eur", "club_id"]
    ].reset_index(drop=True)


def _clean_transfers(transfers: pd.DataFrame) -> pd.DataFrame:
    """Clean transfer facts while keeping fees separate from valuations."""
    required = ("player_id", "transfer_date", "from_club_id", "to_club_id", "transfer_fee")
    _require_columns(transfers, "transfers", required)
    result = transfers[[
        "player_id", "transfer_date", "from_club_id", "to_club_id", "transfer_fee"
    ]].copy()
    result = result.rename(columns={"transfer_date": "date", "transfer_fee": "fee_eur"})
    for column in ["player_id", "from_club_id", "to_club_id"]:
        result[column] = _clean_id(result[column])
    result["date"] = pd.to_datetime(result["date"], errors="coerce")
    result["fee_eur"] = pd.to_numeric(result["fee_eur"], errors="coerce")
    result.loc[
        ~np.isfinite(result["fee_eur"]) | result["fee_eur"].lt(0), "fee_eur"
    ] = np.nan
    return result.dropna(subset=["player_id", "date"]).drop_duplicates().sort_values(
        ["date", "player_id"]
    ).reset_index(drop=True)


def _clubs_by_season(
    player_seasons: pd.DataFrame,
    transfers: pd.DataFrame,
    players: pd.DataFrame,
    clubs: pd.DataFrame,
    valuation_history: pd.DataFrame,
) -> pd.DataFrame:
    """Build club-season context using only transfers dated before each season."""
    output_columns = [
        "club_id", "club_name", "league", "season_start_year",
        "squad_market_value_eur", "estimated_budget_eur", "budget_method",
        "median_signing_age", "median_signing_fee_eur", "signings_count",
        "positions_signed",
    ]
    assignments = player_seasons.dropna(subset=["club_id_at_season"]).copy()
    assignments["club_id_at_season"] = _clean_id(assignments["club_id_at_season"])
    assignments["club_id"] = assignments["club_id_at_season"]
    assignments["season_start_year"] = pd.to_numeric(
        assignments["season"].str[:4], errors="coerce"
    ).astype("Int64")
    if assignments.empty:
        return pd.DataFrame(columns=output_columns)
    base = assignments[[
        "club_id_at_season", "club_name_at_season", "league", "season_start_year"
    ]].drop_duplicates().rename(columns={"club_id_at_season": "club_id"})
    squad = assignments.groupby(
        ["club_id", "season_start_year"], as_index=False
    )["historical_market_value_in_eur"].sum(min_count=1).rename(
        columns={"historical_market_value_in_eur": "squad_market_value_eur"}
    )
    result = base.merge(squad, on=["club_id", "season_start_year"], how="left")
    result = result.rename(columns={"club_name_at_season": "club_name"})
    result["estimated_budget_eur"] = np.nan
    result["budget_method"] = (
        "mean annual incoming fees in the previous three seasons; "
        "unknown fees excluded; no prior window yields null"
    )
    result["median_signing_age"] = np.nan
    result["median_signing_fee_eur"] = np.nan
    result["signings_count"] = 0
    result["positions_signed"] = pd.NA
    if transfers.empty:
        return result[output_columns]
    transfer_rows = transfers.copy()
    dob = players[["player_id", "date_of_birth", "position"]].copy()
    dob["date_of_birth"] = pd.to_datetime(dob["date_of_birth"], errors="coerce")
    transfer_rows = transfer_rows.merge(dob, on="player_id", how="left")
    transfer_rows["transfer_year"] = transfer_rows["date"].dt.year
    transfer_rows["signing_age"] = (
        transfer_rows["date"].dt.year
        - transfer_rows["date_of_birth"].dt.year
        - (
            (transfer_rows["date"].dt.month < transfer_rows["date_of_birth"].dt.month)
            | (
                (transfer_rows["date"].dt.month == transfer_rows["date_of_birth"].dt.month)
                & (transfer_rows["date"].dt.day < transfer_rows["date_of_birth"].dt.day)
            )
        ).astype("Int64")
    )
    for row_index, row in result.iterrows():
        season_start = int(row["season_start_year"])
        window_start = pd.Timestamp(year=season_start - 3, month=7, day=1)
        cutoff = pd.Timestamp(year=season_start, month=7, day=1)
        incoming = transfer_rows[
            (transfer_rows["to_club_id"] == row["club_id"])
            & (transfer_rows["date"] >= window_start)
            & (transfer_rows["date"] < cutoff)
        ]
        result.loc[row_index, "signings_count"] = len(incoming)
        fees = incoming["fee_eur"].dropna()
        if not fees.empty:
            result.loc[row_index, "median_signing_fee_eur"] = fees.median()
            result.loc[row_index, "estimated_budget_eur"] = fees.sum() / 3
        ages = incoming["signing_age"].dropna()
        if not ages.empty:
            result.loc[row_index, "median_signing_age"] = ages.median()
        positions = incoming["position"].dropna().astype(str).drop_duplicates().tolist()
        if positions:
            result.loc[row_index, "positions_signed"] = "|".join(sorted(positions))
    return result[output_columns]


def _quality_flags(
    frame: pd.DataFrame, valuation_history: pd.DataFrame
) -> pd.DataFrame:
    """Add counts available at each row's feature cutoff, without future leakage."""
    frame = frame.sort_values(["player_id", "feature_cutoff_date"]).copy()
    frame["seasons_available"] = frame.groupby("player_id").cumcount() + 1
    history = valuation_history.sort_values(["player_id", "date"])
    dates_by_player = {
        player_id: dates.to_numpy(dtype="datetime64[ns]")
        for player_id, dates in history.groupby("player_id")["date"]
    }
    frame["valuations_available"] = [
        int(np.searchsorted(
            dates_by_player.get(player_id, np.array([], dtype="datetime64[ns]")),
            np.datetime64(cutoff),
            side="right",
        ))
        for player_id, cutoff in zip(frame["player_id"], frame["feature_cutoff_date"])
    ]
    return frame


def _aggregate_appearances(appearances: pd.DataFrame) -> pd.DataFrame:
    required = ("player_id", "date", "minutes_played", "goals", "assists")
    _require_columns(appearances, "appearances", required)
    appearances = appearances.copy()
    appearances["player_id"] = _clean_id(appearances["player_id"])
    appearances["date"] = pd.to_datetime(appearances["date"], errors="coerce")
    numeric = ["minutes_played", "goals", "assists", "yellow_cards", "red_cards"]
    for column in numeric:
        values = pd.to_numeric(
            appearances.get(column, pd.Series(float("nan"), index=appearances.index)), errors="coerce"
        )
        appearances[column] = values.where(np.isfinite(values) & values.ge(0))
    appearances["season"] = _season(appearances["date"])
    appearances = appearances.dropna(subset=["player_id", "season"])
    groups = appearances.groupby(["player_id", "season"])
    grouped = groups[numeric].sum(min_count=1)
    # A partial sum is not a complete season total: preserve missing observations.
    counts = groups[numeric].count()
    grouped = grouped.where(counts.eq(groups.size(), axis=0)).reset_index()
    season_counts = groups.size().rename("season_appearances").reset_index()
    grouped = grouped.merge(season_counts, on=["player_id", "season"])
    grouped = grouped.sort_values(["player_id", "season"])
    grouped["appearances_at_cutoff"] = grouped.groupby("player_id")["season_appearances"].cumsum()
    grouped["feature_cutoff_date"] = _season_end(grouped["season"])
    appearance_counts = (
        appearances.groupby("player_id").size().rename("total_filtered_appearances")
    )
    grouped = grouped.merge(appearance_counts, on="player_id", how="left")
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
    values = values[["player_id", "date", "market_value_in_eur"]].copy()
    values["player_id"] = _clean_id(values["player_id"])
    values["date"] = pd.to_datetime(values["date"], errors="coerce")
    values["market_value_in_eur"] = pd.to_numeric(
        values["market_value_in_eur"], errors="coerce"
    )
    values = values.dropna(subset=["player_id", "date", "market_value_in_eur"])
    values = values[np.isfinite(values["market_value_in_eur"]) & values["market_value_in_eur"].ge(0)]
    values = values.drop_duplicates()
    if values.duplicated(["player_id", "date"]).any():
        raise ValueError("Conflicting valuations for the same player/date")
    values = values.sort_values(["date", "player_id"])
    requested = seasons[["player_id", "season"]].drop_duplicates().copy()
    requested["season_end"] = _season_end(requested["season"])
    requested = requested.sort_values(["season_end", "player_id"])
    aligned = pd.merge_asof(
        requested,
        values[["player_id", "date", "market_value_in_eur"]],
        left_on="season_end",
        right_on="date",
        by="player_id",
        direction="backward",
    ).drop(columns=["season_end"])
    return aligned.rename(columns={"market_value_in_eur": "historical_market_value_in_eur",
                                   "date": "historical_valuation_date"})


def build_training_dataset(cleaned: pd.DataFrame, values: pd.DataFrame,
                           minimum_appearances: int = 20) -> pd.DataFrame:
    """First observed value after season end (at most 365 days), no future eligibility."""
    target = VALUATION_TARGET
    columns = ["player_id", "season", *VALUATION_FEATURES,
               "feature_cutoff_date", "valuation_date", target, "currency"]
    # Lifetime eligibility is fine for the recruitment catalogue, but using it here
    # would let future appearances determine whether a historical row is trainable.
    left = cleaned.loc[cleaned["appearances_at_cutoff"] >= minimum_appearances,
                       [c for c in columns if c not in ["valuation_date", target, "currency"]]].copy()
    if left.empty:
        return pd.DataFrame(columns=columns)
    right = values[["player_id", "date", "market_value_in_eur"]].copy()
    right["player_id"] = _clean_id(right["player_id"])
    right["date"] = pd.to_datetime(right["date"], errors="coerce")
    right["market_value_in_eur"] = pd.to_numeric(right["market_value_in_eur"], errors="coerce")
    right = right.dropna().drop_duplicates()
    right = right[np.isfinite(right["market_value_in_eur"]) & right["market_value_in_eur"].ge(0)]
    if right.duplicated(["player_id", "date"]).any():
        raise ValueError("Conflicting valuations for the same player/date")
    # Forward matching is deliberate: backward matching would label a complete
    # season with a price observed before some of that season's performances.
    training = pd.merge_asof(
        left.sort_values(["feature_cutoff_date", "player_id"]),
        right.sort_values(["date", "player_id"]),
        left_on="feature_cutoff_date", right_on="date", by="player_id",
        direction="forward", allow_exact_matches=False, tolerance=pd.Timedelta(days=365),
    ).rename(columns={"date": "valuation_date", "market_value_in_eur": target})
    training = training.dropna(subset=["valuation_date", target])
    training["currency"] = CURRENCY
    # In case one valuation matches adjacent annual snapshots, keep the newest features.
    return training.sort_values("feature_cutoff_date").drop_duplicates(
        ["player_id", "valuation_date"], keep="last")[columns].reset_index(drop=True)


def build_dataset(
    raw_dir: Path = Path("data/raw"),
    output: Path = Path("data/cleaned_players.csv"),
    processed_dir: Path = Path("data/processed"),
    minimum_appearances: int = 20,
) -> pd.DataFrame:
    """Build the filtered player-season dataset and return it."""
    if minimum_appearances < 1:
        raise ValueError("minimum_appearances must be positive")
    players = _clean_players(read_table(raw_dir, "players"))
    filtered_appearances = _filter_appearances(
        read_table(raw_dir, "appearances"), read_table(raw_dir, "games")
    )
    processed_dir.mkdir(parents=True, exist_ok=True)
    filtered_appearances.to_csv(processed_dir / "filtered_appearances.csv", index=False)
    filtered_games = filtered_appearances[
        ["game_id", "competition_id", "round"]
    ].drop_duplicates()
    filtered_games.to_csv(processed_dir / "filtered_games.csv", index=False)
    clubs_raw = _read_optional_table(
        raw_dir, "clubs", ("club_id", "name", "domestic_competition_id")
    )
    transfers_raw = _read_optional_table(
        raw_dir, "transfers",
        ("player_id", "transfer_date", "from_club_id", "to_club_id", "transfer_fee"),
    )
    raw_values = read_table(raw_dir, "player_valuations")
    valuation_history = _clean_valuation_history(raw_values)
    valuation_history.to_csv(processed_dir / "valuation_history.csv", index=False)
    if transfers_raw.empty:
        cleaned_transfers = pd.DataFrame(
            columns=["player_id", "date", "from_club_id", "to_club_id", "fee_eur"]
        )
    else:
        cleaned_transfers = _clean_transfers(transfers_raw)
    cleaned_transfers.to_csv(processed_dir / "transfers.csv", index=False)
    performance = _aggregate_appearances(filtered_appearances)
    season_clubs = _season_clubs(filtered_appearances, clubs_raw)
    performance = performance.merge(
        season_clubs, on=["player_id", "season"], how="left", validate="one_to_one"
    )
    eligible_ids = performance.loc[
        performance["total_filtered_appearances"] >= minimum_appearances, "player_id"
    ].unique()
    values = _historical_values(raw_values, performance)
    result = performance.merge(
        players, on="player_id", how="left", validate="many_to_one"
    )
    result = result.merge(
        values, on=["player_id", "season"], how="left", validate="one_to_one"
    )
    result = _quality_flags(result, valuation_history)
    result["season_start_year"] = pd.to_numeric(
        result["season"].str[:4], errors="coerce"
    ).astype("Int64")
    birthdays = pd.to_datetime(result["date_of_birth"], errors="coerce")
    # Whole years on July 1, not simply year subtraction.
    result["age_at_season_start"] = (
        result["season_start_year"] - birthdays.dt.year
        - ((birthdays.dt.month > 7) | ((birthdays.dt.month == 7) & (birthdays.dt.day > 1))).astype(int)
    ).astype("Int64")
    result["age_at_season_start"] = result["age_at_season_start"].where(result["age_at_season_start"].ge(0))
    result = result.sort_values(["season_start_year", "player_id"]).reset_index(drop=True)
    result.to_csv(processed_dir / "player_season.csv", index=False)
    clubs_by_season = _clubs_by_season(
        result, cleaned_transfers, players, clubs_raw, valuation_history
    )
    clubs_by_season.to_csv(processed_dir / "clubs.csv", index=False)
    cleaned = result[result["player_id"].isin(eligible_ids)].copy()
    output.parent.mkdir(parents=True, exist_ok=True)
    cleaned.to_csv(output, index=False)
    training = build_training_dataset(cleaned, raw_values, minimum_appearances)
    training.to_csv(processed_dir / "valuation_training.csv", index=False)
    report = {
        "source": "https://github.com/dcaribou/transfermarkt-datasets",
        "allowed_competitions": sorted(ALLOWED_COMPETITIONS),
        "international_rounds": "quarter-finals, semi-finals, final only",
        "minimum_appearances": minimum_appearances,
        "filtered_appearance_rows": len(filtered_appearances),
        "cleaned_player_seasons": len(cleaned), "training_rows": len(training),
        "training_eligible_snapshots": int(cleaned["appearances_at_cutoff"].ge(minimum_appearances).sum()),
        "missing_cleaned_values": {k: int(v) for k, v in cleaned.isna().sum().items()},
        "training_target": "first valuation strictly after season end, within 365 days",
        "missing_stats": "preserved as null, never inferred as zero",
    }
    (processed_dir / "pipeline_report.json").write_text(json.dumps(report, indent=2) + "\n")
    return cleaned


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--download", action="store_true", help="download source tables before building"
    )
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--output", type=Path, default=Path("data/cleaned_players.csv"))
    parser.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--minimum-appearances", type=int, default=20)
    args = parser.parse_args()
    if args.download:
        download_tables(args.raw_dir)
    dataset = build_dataset(
        args.raw_dir, args.output, args.processed_dir, args.minimum_appearances
    )
    print(f"Wrote {len(dataset):,} player-season rows to {args.output}")


if __name__ == "__main__":
    main()
