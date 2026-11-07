"""Actual fit/serve regression checks for the enhanced Developer 2 component."""
import numpy as np
import pandas as pd
import pytest

from valuation.data import feature_frame, load_data
from valuation.models import PreviousValueRegressor
from valuation.train_model import train_model
from valuation.prediction import predict_player_value, predict_player_value_with_error_band
from valuation.tests.synthetic_data import random_testing_frame
from valuation.prepare_data import prepare_data
from data.data_pipeline import build_dataset
from data.tests.test_pipeline_integration import source_tables
from recruitment.valuation import model_input
from recruitment.recruitment_engine import recommend_players


def test_previous_baseline_and_fallback():
    frame = pd.DataFrame({"previous_market_value_in_eur": [100, np.nan, 0]})
    model = PreviousValueRegressor().fit(frame, [20, 40, 60])
    np.testing.assert_array_equal(model.predict(frame), [100, 40, 0])


def test_previous_value_requires_past_provenance_and_signed_trends():
    row = random_testing_frame().iloc[:1].copy()
    row["previous_market_value_in_eur"] = 100
    with pytest.raises(ValueError, match="require"):
        feature_frame(row)
    row["previous_valuation_date"] = "2030-01-01"
    with pytest.raises(ValueError, match="on or before"):
        feature_frame(row)
    row["previous_valuation_date"] = "2023-12-01"
    row["goals_change"] = -3
    assert feature_frame(row).goals_change.iloc[0] == -3
    row["previous_market_value_in_eur"] = -1
    with pytest.raises(ValueError):
        feature_frame(row)


def test_baseline_can_win_and_be_served(tmp_path, monkeypatch):
    frame = random_testing_frame(players_per_date=8)
    # Exact persistence is deliberately learnable only via the last known value.
    frame["previous_market_value_in_eur"] = frame.next_market_value_in_eur
    frame["previous_valuation_date"] = frame.feature_cutoff_date
    path = tmp_path / "TEST_ONLY.csv"; frame.to_csv(path, index=False)
    model = tmp_path / "TEST_ONLY.joblib"
    report = train_model(path, model)
    assert report["selected_model"] == "PreviousValueBaseline"
    assert report["test"]["mae_eur"] == 0
    assert report["test_previous_value_baseline"]["mae_eur"] == 0
    assert report["previous_value_coverage"]["test"] == 1
    assert sum(g["rows"] for g in report["test_breakdowns"]["price_band"].values()) == report["test"]["rows"]
    monkeypatch.setenv("VALUATION_MODEL_PATH", str(model))
    row = frame.iloc[-1].to_dict()
    result = predict_player_value(row)
    assert result["predicted_value"] == row["previous_market_value_in_eur"]
    band = predict_player_value_with_error_band(row)["historical_error_band"]
    assert band["lower"] <= result["predicted_value"] <= band["upper"]
    # Changing the future target or evaluation horizon must never change a prediction.
    row["next_market_value_in_eur"] = 1
    row["prediction_horizon_days"] = 999
    assert result == predict_player_value(row)
    frame["previous_valuation_date"] = "2030-01-01"
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match="on or before"):
        load_data(path)


def test_horizon_filter_is_reported(tmp_path):
    frame = random_testing_frame(players_per_date=4)
    # Preserve dates but create both 19-day and 49-day forecast horizons.
    dates = pd.to_datetime(frame.feature_cutoff_date)
    frame["feature_cutoff_date"] = (dates - pd.to_timedelta(np.where(frame.index % 2, 30, 0), unit="D")).dt.strftime("%Y-%m-%d")
    path = tmp_path / "TEST_ONLY.csv"; frame.to_csv(path, index=False)
    report = train_model(path, tmp_path / "TEST_ONLY.joblib", max_horizon_days=30)
    assert report["excluded_by_horizon"] == 20
    assert set(report["test_breakdowns"]["horizon_days"]) == {"1-30"}
    with pytest.raises(ValueError, match="between"):
        train_model(path, tmp_path / "invalid.joblib", max_horizon_days=0)


def test_enriched_pipeline_model_and_recruitment(tmp_path, monkeypatch):
    raw = source_tables(tmp_path)
    cleaned = tmp_path / "cleaned.csv"; processed = tmp_path / "processed"
    build_dataset(raw, cleaned, processed)
    players, training = prepare_data(cleaned, processed / "filtered_appearances.csv",
        processed / "valuation_training.csv", tmp_path / "players.csv", tmp_path / "training.csv")
    model = tmp_path / "TEST_ONLY.joblib"
    train_model(tmp_path / "training.csv", model)
    monkeypatch.setenv("VALUATION_MODEL_PATH", str(model))
    player = players.iloc[-1].to_dict()
    assert predict_player_value(player) == predict_player_value(model_input(player))
    # Unknown leagues must encode safely without retraining the pipeline.
    player["historical_domestic_competition_id"] = "UNSEEN"
    assert np.isfinite(predict_player_value(player)["predicted_value"])
    recs = recommend_players({"club": "TEST A", "position": "Defensive Midfield", "budget": 1e9}, players)["recommendations"]
    assert recs and all(r["club"] != "TEST A" for r in recs)
