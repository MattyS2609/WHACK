import numpy as np
import pandas as pd
import pytest

from valuation import serving


def _serving_csv(tmp_path):
    rows = [
        {"player_id": 7, "season_start_year": 2023, "age_at_season_start": 22, "minutes_played": 2000,
         "goals": 4, "assists": 2, "feature_cutoff_date": "2024-05-31", "previous_valuation_date": "2024-01-10",
         "previous_market_value_in_eur": 20_000_000, "historical_domestic_competition_id": "GB1"},
        {"player_id": 7, "season_start_year": 2024, "age_at_season_start": 23, "minutes_played": 2500,
         "goals": 6, "assists": 3, "feature_cutoff_date": "2025-05-31", "previous_valuation_date": "2025-02-01",
         "previous_market_value_in_eur": 30_000_000, "historical_domestic_competition_id": "GB1"},
    ]
    path = tmp_path / "valuation_players.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


def _echo_previous_value(inputs):
    value = inputs.get("previous_market_value_in_eur")
    return {"predicted_value": float(value) if value is not None else -1.0, "currency": "EUR",
            "model": "PreviousValueBaseline", "inputs_seen": dict(inputs)}


def test_dataset_players_are_valued_from_their_latest_serving_row(tmp_path, monkeypatch):
    monkeypatch.setattr(serving, "predict_player_value_with_error_band", _echo_previous_value)

    result = serving.value_player(7, path=_serving_csv(tmp_path))

    assert result["predicted_value"] == 30_000_000
    assert result["inputs_seen"]["previous_valuation_date"] == "2025-02-01"
    assert result["prediction_as_of"] == "2025-05-31"


def test_unknown_dataset_player_returns_none(tmp_path):
    assert serving.value_player(999, path=_serving_csv(tmp_path)) is None


def test_custom_profile_with_previous_value_uses_the_selected_model(monkeypatch):
    monkeypatch.setattr(serving, "predict_player_value_with_error_band", _echo_previous_value)

    result = serving.value_custom_profile({"age": 21, "minutes_played": 2000, "goals": 5, "assists": 3,
                                           "previous_value": 12_000_000, "previous_valuation_date": "2026-01-01"})

    assert result["predicted_value"] == 12_000_000
    assert result["inputs_seen"]["feature_cutoff_date"] >= "2026-01-01"


def _training_csv(tmp_path, rows=600):
    rng = np.random.default_rng(0)
    goals = rng.integers(0, 20, rows)
    dates = pd.date_range("2015-07-01", periods=rows, freq="7D")
    frame = pd.DataFrame({
        "player_id": np.arange(rows), "age_at_season_start": rng.integers(18, 34, rows),
        "minutes_played": rng.integers(500, 3400, rows), "goals": goals, "assists": rng.integers(0, 10, rows),
        "next_market_value_in_eur": 1_000_000 + goals * 2_000_000.0,
        "valuation_date": dates, "feature_cutoff_date": dates - pd.Timedelta(days=30), "currency": "EUR",
    })
    path = tmp_path / "training.csv"
    frame.to_csv(path, index=False)
    return path


def test_custom_profile_without_previous_value_uses_a_labelled_statistics_model(tmp_path):
    path = _training_csv(tmp_path)

    scorer = serving.value_custom_profile({"age": 24, "minutes_played": 3000, "goals": 18, "assists": 5},
                                          training_path=path)
    quiet = serving.value_custom_profile({"age": 24, "minutes_played": 3000, "goals": 1, "assists": 5},
                                         training_path=path)

    assert scorer["model"] == "StatisticsOnlyXGBoost"
    assert scorer["predicted_value"] > quiet["predicted_value"] * 3
    band = scorer["historical_error_band"]
    assert band["lower"] <= scorer["predicted_value"] <= band["upper"]
    assert "previous valuation" in scorer["note"]


def test_previous_value_without_a_valid_number_is_rejected():
    with pytest.raises(ValueError):
        serving.value_custom_profile({"age": 24, "previous_value": -5})
