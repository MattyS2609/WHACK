"""Enrich existing pipeline outputs without changing the source cleaning rules."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from data.contracts import DATA_DIR, VALUATION_FEATURES
from .features import DOMESTIC_COMPETITIONS, OPTIONAL_NUMERIC_FEATURES, CATEGORICAL_FEATURES


def enrich_players(players, appearances):
    """One row per player-season; only facts available at that season's cutoff.

    Current profile club, position, nationality and league are deliberately ignored.
    Prior-season joins require the immediately preceding year, not merely a previous
    observed row. Missing history remains missing rather than becoming zero.
    """
    required = {"player_id", "season", "season_start_year", "feature_cutoff_date",
                "historical_market_value_in_eur", "historical_valuation_date", *VALUATION_FEATURES}
    missing = required - set(players)
    if missing:
        raise ValueError(f"Missing cleaned player columns: {', '.join(sorted(missing))}")
    result = players.copy()
    result["player_id"] = result.player_id.astype(str)
    if result.duplicated(["player_id", "season_start_year"]).any():
        raise ValueError("Duplicate player-season feature snapshots")
    result["feature_cutoff_date"] = pd.to_datetime(result.feature_cutoff_date, utc=True, errors="raise")
    result["previous_valuation_date"] = pd.to_datetime(result.historical_valuation_date, utc=True, errors="raise")
    result["previous_market_value_in_eur"] = pd.to_numeric(result.historical_market_value_in_eur, errors="raise")
    has_value = result.previous_market_value_in_eur.notna()
    if (has_value & (result.previous_valuation_date.isna() | result.feature_cutoff_date.isna())).any():
        raise ValueError("Previous valuations need a date and feature cutoff")
    if (result.previous_valuation_date > result.feature_cutoff_date).any():
        raise ValueError("Previous valuation cannot be after the feature cutoff")
    result["previous_valuation_age_days"] = (result.feature_cutoff_date - result.previous_valuation_date).dt.days
    result.loc[~has_value, "previous_valuation_age_days"] = np.nan

    # Join last season's raw statistics before computing signed year-on-year changes.
    stats = ["minutes_played", "goals", "assists"]
    prior = result[["player_id", "season_start_year", *stats]].copy()
    prior["season_start_year"] += 1
    prior = prior.rename(columns={stat: f"previous_season_{stat}" for stat in stats})
    # Allow regenerating from an already enriched file without suffix collisions.
    result = result.drop(columns=[f"previous_season_{s}" for s in stats], errors="ignore")
    result = result.merge(prior, on=["player_id", "season_start_year"], how="left", validate="one_to_one")
    for stat, delta in zip(stats, ["minutes_change", "goals_change", "assists_change"]):
        result[delta] = result[stat] - result[f"previous_season_{stat}"]

    # Select the domestic competition with the most observed minutes that season.
    # European cups and international tournaments are not a player's domestic league.
    needed = {"player_id", "date", "competition_id", "minutes_played"}
    if not needed <= set(appearances):
        raise ValueError(f"Missing appearance columns: {', '.join(sorted(needed - set(appearances)))}")
    apps = appearances.copy()
    apps["player_id"] = apps.player_id.astype(str)
    apps["date"] = pd.to_datetime(apps.date, utc=True, errors="coerce")
    apps["competition_id"] = apps.competition_id.astype("string").str.upper()
    apps["season_start_year"] = apps.date.dt.year.where(apps.date.dt.month >= 7, apps.date.dt.year - 1)
    apps["minutes_played"] = pd.to_numeric(apps.minutes_played, errors="coerce")
    apps = apps[apps.competition_id.isin(DOMESTIC_COMPETITIONS)]
    apps = apps.merge(result[["player_id", "season_start_year", "feature_cutoff_date"]],
                      on=["player_id", "season_start_year"], how="inner", validate="many_to_one")
    apps = apps[(apps.date <= apps.feature_cutoff_date) & np.isfinite(apps.minutes_played) & apps.minutes_played.ge(0)]
    totals = apps.groupby(["player_id", "season_start_year", "competition_id"], as_index=False).minutes_played.sum()
    primary = totals.sort_values(["minutes_played", "competition_id"], ascending=[False, True]).drop_duplicates(["player_id", "season_start_year"])
    primary = primary.rename(columns={"competition_id": "historical_domestic_competition_id"})
    result = result.drop(columns=["historical_domestic_competition_id"], errors="ignore")
    result = result.merge(primary[["player_id", "season_start_year", "historical_domestic_competition_id"]],
                          on=["player_id", "season_start_year"], how="left", validate="one_to_one")
    return result


def prepare_data(cleaned_path, appearances_path, training_path, players_output, training_output):
    """Write enriched serving and training snapshots; never overwrite source inputs."""
    paths = [Path(p) for p in [cleaned_path, appearances_path, training_path, players_output, training_output]]
    if len({p.resolve() for p in paths}) != len(paths):
        raise ValueError("Preparation input and output paths must all differ")
    cleaned, appearances, training = [pd.read_csv(p, dtype={"player_id": str}) for p in paths[:3]]
    enriched = enrich_players(cleaned, appearances)
    training["feature_cutoff_date"] = pd.to_datetime(training.feature_cutoff_date, utc=True, errors="raise")
    keys = ["player_id", "season", "feature_cutoff_date"]
    extras = [*OPTIONAL_NUMERIC_FEATURES, *CATEGORICAL_FEATURES, "previous_valuation_date"]
    training = training.drop(columns=extras, errors="ignore")
    # The match must use the exact historical snapshot, never a player's latest row.
    # Check base-feature parity as well so stale training CSVs cannot silently mix runs.
    joined = training.merge(enriched[keys + list(VALUATION_FEATURES) + extras], on=keys,
                            how="left", validate="one_to_one", indicator=True, suffixes=("", "_prepared"))
    if not joined["_merge"].eq("both").all():
        raise ValueError("Training rows have no matching cleaned feature snapshot")
    for feature in VALUATION_FEATURES:
        other = f"{feature}_prepared"
        if not (joined[feature].eq(joined[other]) | (joined[feature].isna() & joined[other].isna())).all():
            raise ValueError(f"Training and cleaned feature values disagree: {feature}")
        joined = joined.drop(columns=other)
    joined = joined.drop(columns="_merge")
    for path, frame in [(paths[3], enriched), (paths[4], joined)]:
        path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(path, index=False)
    return enriched, joined


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cleaned", type=Path, default=DATA_DIR / "cleaned_players.csv")
    parser.add_argument("--appearances", type=Path, default=DATA_DIR / "processed/filtered_appearances.csv")
    parser.add_argument("--training", type=Path, default=DATA_DIR / "processed/valuation_training.csv")
    parser.add_argument("--players-output", type=Path, default=DATA_DIR / "processed/valuation_players.csv")
    parser.add_argument("--output", type=Path, default=DATA_DIR / "processed/valuation_training_enriched.csv")
    args = parser.parse_args()
    players, training = prepare_data(args.cleaned, args.appearances, args.training, args.players_output, args.output)
    print(f"Wrote {len(players)} enriched player snapshots and {len(training)} training rows")


if __name__ == "__main__":
    main()
