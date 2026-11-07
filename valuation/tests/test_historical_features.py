"""Leakage and provenance regression checks using synthetic source snapshots."""
import pandas as pd
import pytest
from valuation.prepare_data import enrich_players, prepare_data
from data.tests.test_pipeline_integration import source_tables
from data.data_pipeline import build_dataset


def test_enriched_training_matches_serving_and_history(tmp_path):
    raw = source_tables(tmp_path)
    cleaned = tmp_path / "cleaned.csv"
    processed = tmp_path / "processed"
    build_dataset(raw, cleaned, processed)
    players, training = prepare_data(cleaned, processed / "filtered_appearances.csv",
        processed / "valuation_training.csv", tmp_path / "players.csv", tmp_path / "training.csv")
    assert players.previous_market_value_in_eur.eq(2).all()  # cutoff-day price, not future label
    assert players.previous_valuation_age_days.eq(0).all()
    assert players.historical_domestic_competition_id.eq("GB1").all()
    first = players.season_start_year.eq(2020)
    assert players.loc[first, "previous_season_minutes_played"].isna().all()
    assert players.loc[~first, "previous_season_minutes_played"].eq(1800).all()
    assert players.loc[~first, "minutes_change"].eq(0).all()
    assert training.previous_market_value_in_eur.eq(2).all()
    assert training.next_market_value_in_eur.gt(1000000).all()


def test_future_values_and_missing_previous_year(tmp_path):
    raw = source_tables(tmp_path)
    cleaned = build_dataset(raw, tmp_path / "cleaned.csv", tmp_path / "processed")
    apps = pd.read_csv(tmp_path / "processed/filtered_appearances.csv")
    gap = cleaned[cleaned.season_start_year.ne(2021)]
    result = enrich_players(gap, apps)
    assert result.loc[result.season_start_year.eq(2022), "previous_season_goals"].isna().all()
    cleaned["historical_valuation_date"] = "2030-01-01"
    with pytest.raises(ValueError, match="after the feature cutoff"):
        enrich_players(cleaned, apps)


def test_league_uses_historical_domestic_minutes_only(tmp_path):
    raw = source_tables(tmp_path)
    cleaned = build_dataset(raw, tmp_path / "cleaned.csv", tmp_path / "processed")
    apps = pd.read_csv(tmp_path / "processed/filtered_appearances.csv")
    apps.loc[apps.player_id.eq(1), "competition_id"] = "CL"
    result = enrich_players(cleaned, apps)
    assert result.loc[result.player_id.eq("1"), "historical_domestic_competition_id"].isna().all()
    assert result.loc[result.player_id.ne("1"), "historical_domestic_competition_id"].eq("GB1").all()
