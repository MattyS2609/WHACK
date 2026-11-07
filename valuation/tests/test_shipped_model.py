"""Exercise the shipped artifact through the same interface as the API."""

from valuation.config import MODEL_PATH
from valuation.prediction import predict_player_value_with_error_band


def test_shipped_model_predicts_value_and_descriptive_band(monkeypatch):
    monkeypatch.setenv("VALUATION_MODEL_PATH", str(MODEL_PATH))
    result = predict_player_value_with_error_band({
        "age_at_season_start": 24, "minutes_played": 2400,
        "goals": 8, "assists": 5, "previous_market_value_in_eur": 10_000_000,
        "previous_valuation_date": "2023-06-01", "feature_cutoff_date": "2023-07-01",
    })
    assert result["currency"] == "EUR"
    assert result["predicted_value"] > 0
    band = result["historical_error_band"]
    assert 0 <= band["lower"] <= result["predicted_value"] < band["upper"]
    assert "no guaranteed" in band["note"]
