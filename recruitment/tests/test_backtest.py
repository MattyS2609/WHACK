import pandas as pd
import pytest

from recruitment.backtest import backtest_forecasts, backtest_recommendations
from research.hypotheses import finalize

# Fields Developer 2's research engine needs to Holm-adjust and judge an external result.
RESEARCH_FIELDS = {"id", "question", "baseline_label", "challenger_label", "improvement_eur", "ci_95",
                   "p_value", "seasons_won", "seasons_won_count", "test_seasons_count", "per_season"}


def _row(player_id, season, value, goals=2, position="Centre-Forward", age=None, **extra):
    return {"player_id": player_id, "season_start_year": season, "sub_position": position,
            "age_at_season_start": age if age is not None else 20 + season - 2020,
            "minutes_played": 2500, "goals": goals, "assists": 1, "historical_market_value_in_eur": value,
            "market_value_in_eur": 99_000_000, "name": f"P{player_id}", "current_club_name": "A", **extra}


def _steady_growth(players=10):
    """Every player gains exactly 2m per season, so similar players predict it perfectly."""
    return pd.DataFrame([_row(pid, season, 5_000_000 + pid * 100_000 + (season - 2020) * 2_000_000)
                         for pid in range(players) for season in range(2020, 2025)])


def test_forecast_backtest_beats_unchanged_value_when_growth_is_predictable():
    result = backtest_forecasts(_steady_growth(), as_of_season=[2022, 2023], draws=200)

    assert result["id"] == "R1-forecast"
    assert result["baseline"]["model"] == "value_unchanged"
    assert result["improvement_eur"] == pytest.approx(2_000_000, rel=0.05)
    assert result["seasons_won"] == "2/2"
    assert result["ci_95"][0] > 0
    assert result["p_value"] < 0.05


def test_forecast_backtest_uses_season_values_not_todays_value():
    result = backtest_forecasts(_steady_growth(), as_of_season=2022, draws=50)

    # market_value_in_eur (today's value) is 99m on every row; season values are ~10m.
    assert result["baseline_mae"] == pytest.approx(2_000_000, rel=0.05)


def test_recommendation_backtest_detects_scorers_gaining_more_than_price_peers():
    rows = []
    for pid in range(24):
        scorer = pid % 2 == 0
        for season in (2022, 2023):
            gain = 3_000_000 if scorer and season == 2023 else 0
            rows.append(_row(pid, season, 10_000_000 + gain, goals=15 if scorer else 0, age=24))
    result = backtest_recommendations(pd.DataFrame(rows), as_of_season=2022, top_n=6, draws=200)

    assert result["id"] == "R2-recommendations"
    assert result["improvement_eur"] > 0
    assert result["seasons_won"] == "1/1"


def test_backtests_produce_results_the_research_engine_can_judge():
    forecast = backtest_forecasts(_steady_growth(), as_of_season=[2022, 2023], draws=50)
    recommendations = backtest_recommendations(_steady_growth(), as_of_season=[2022, 2023], draws=50)

    for result in (forecast, recommendations):
        assert RESEARCH_FIELDS <= set(result)
    judged = finalize([forecast, recommendations])
    assert {r["verdict"] for r in judged} <= {"real", "lucky", "rejected", "inconclusive"}


def test_backtest_without_observations_is_inconclusive():
    result = backtest_forecasts(_steady_growth(), as_of_season=2030, draws=10)

    assert result["rows"] == 0
    assert result["verdict"] == "inconclusive"


def test_external_results_match_the_research_engine_contract():
    from recruitment.backtest import external_result
    from research.external import normalize_external_result

    players = _steady_growth()
    for result in (backtest_forecasts(players, draws=50), backtest_recommendations(players, draws=50)):
        external = external_result(result)
        normalized = normalize_external_result(external)  # raises on any mismatch
        assert normalized["id"] == result["id"]
        assert normalized["test_seasons_count"] >= 3
        assert "permutation" in external["p_value_method"]


def test_record_backtests_adds_r1_and_r2_to_the_report(tmp_path, monkeypatch):
    import json

    from research import config as research_config
    from recruitment.backtest import record_backtests

    from research.report import build_report

    report = build_report([], [], {"source": "test", "sha256": None, "rows": 0, "players": 0,
                                   "seasons_available": []})
    (tmp_path / "latest.json").write_text(json.dumps(report))
    monkeypatch.setattr(research_config, "REPORT_JSON", tmp_path / "latest.json")
    monkeypatch.setattr(research_config, "REPORT_MD", tmp_path / "latest.md")
    players = _steady_growth()

    judged = record_backtests([backtest_forecasts(players, draws=50), backtest_recommendations(players, draws=50)])

    assert [r["id"] for r in judged] == ["R1-forecast", "R2-recommendations"]
    saved = json.loads((tmp_path / "latest.json").read_text())
    assert {"R1-forecast", "R2-recommendations"} <= {r["id"] for r in saved["results"]}
