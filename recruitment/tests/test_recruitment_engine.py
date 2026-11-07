"""Behaviour tests for recommend_players(). Remove the skip marks as each step is built."""

import pandas as pd
import pytest

from recruitment import config
from recruitment.recruitment_engine import recommend_players

DM_REQUEST = {
    "club": "Northbridge FC",
    "position": "Defensive Midfield",
    "budget": 15_000_000,
    "max_age": 25,
    "preferred_attributes": [],
}


def test_weights_sum_to_one():
    assert sum(config.WEIGHTS.values()) == pytest.approx(1.0)


def player_ids(result):
    return {rec["player_id"] for rec in result["recommendations"]}


def test_returns_exactly_the_eligible_defensive_midfielders(players):
    # Excluded: Eli Stub (own club), Tom Pilot (age 27). Everyone else is a different position.
    result = recommend_players(DM_REQUEST, players=players)

    assert player_ids(result) == {12, 13, 19}  # Lee Pretend, Max Proxy, Sam Template


def test_every_recommendation_meets_position_age_and_budget(players):
    result = recommend_players(DM_REQUEST, players=players)

    assert result["recommendations"], "expected at least one candidate"
    for rec in result["recommendations"]:
        assert rec["position"] == DM_REQUEST["position"]
        assert rec["age"] <= DM_REQUEST["max_age"]
        assert rec["predicted_value"] <= DM_REQUEST["budget"]


def test_does_not_recommend_the_clubs_own_players(players):
    result = recommend_players(DM_REQUEST, players=players)

    assert all(rec["club"] != DM_REQUEST["club"] for rec in result["recommendations"])


def test_budget_excludes_players_valued_above_it(players):
    result = recommend_players({**DM_REQUEST, "budget": 12_000_000}, players=players)

    assert player_ids(result) == {13, 19}  # Lee Pretend (€14m) priced out


def test_max_age_is_optional(players):
    request = {k: v for k, v in DM_REQUEST.items() if k != "max_age"}

    assert 20 in player_ids(recommend_players(request, players=players))  # Tom Pilot, 27


def test_no_eligible_players_returns_empty_list(players):
    result = recommend_players({**DM_REQUEST, "budget": 1}, players=players)

    assert result["recommendations"] == []


def test_response_echoes_request_and_currency(players):
    result = recommend_players(DM_REQUEST, players=players)

    assert result["club"] == DM_REQUEST["club"]
    assert result["position"] == DM_REQUEST["position"]
    assert result["currency"] == "EUR"


def test_player_with_several_seasons_appears_once_using_latest_season(players):
    col = config.COLUMNS
    older = players[players["player_id"] == 12].assign(
        **{col["season"]: 2023, col["age"]: 20, col["market_value"]: 9_000_000}
    )
    with_history = pd.concat([players, older], ignore_index=True)

    recs = recommend_players(DM_REQUEST, players=with_history)["recommendations"]
    lee = [rec for rec in recs if rec["player_id"] == 12]

    assert len(lee) == 1
    assert lee[0]["predicted_value"] == 14_000_000


def test_unknown_position_is_rejected_with_the_valid_options(players):
    with pytest.raises(ValueError, match="Defensive Midfield"):
        recommend_players({**DM_REQUEST, "position": "Defensive Midfielder"}, players=players)


def test_missing_required_field_is_rejected(players):
    with pytest.raises(ValueError, match="budget"):
        recommend_players({"club": "Northbridge FC", "position": "Defensive Midfield"}, players=players)


def test_recommendations_are_ranked_by_score_between_0_and_100(players):
    result = recommend_players(DM_REQUEST, players=players)
    scores = [rec["suitability_score"] for rec in result["recommendations"]]

    assert scores == sorted(scores, reverse=True)
    assert all(isinstance(s, int) and 0 <= s <= 100 for s in scores)


def test_score_is_the_weighted_sum_of_its_breakdown(players):
    result = recommend_players(DM_REQUEST, players=players)

    for rec in result["recommendations"]:
        breakdown = rec["score_breakdown"]
        assert set(breakdown) == set(config.WEIGHTS)
        assert all(0 <= v <= 100 for v in breakdown.values())
        weighted = sum(breakdown[k] * w for k, w in config.WEIGHTS.items())
        assert rec["suitability_score"] == pytest.approx(weighted, abs=1)


def test_custom_weights_change_the_ranking(players):
    # All weight on age: Lee (21), Sam (23), Max (24).
    only_age = {"performance": 0, "tactical_fit": 0, "value_for_money": 0, "age_potential": 1}
    result = recommend_players({**DM_REQUEST, "weights": only_age}, players=players)

    assert [rec["player_id"] for rec in result["recommendations"]] == [12, 19, 13]
    assert result["weights"] == only_age


def test_unknown_weight_is_rejected(players):
    with pytest.raises(ValueError, match="pace"):
        recommend_players({**DM_REQUEST, "weights": {"pace": 1}}, players=players)


def test_recommendations_include_explanations_and_real_stats(players):
    recs = recommend_players(DM_REQUEST, players=players)["recommendations"]
    sam = next(rec for rec in recs if rec["player_id"] == 19)  # Sam Template

    assert sam["stats"] == {"minutes_played": 2900, "goals": 3, "assists": 2}  # no league column yet
    for rec in recs:
        assert isinstance(rec["strengths"], list) and isinstance(rec["weaknesses"], list)
        assert all(isinstance(line, str) for line in rec["strengths"] + rec["weaknesses"])
    assert any(rec["strengths"] or rec["weaknesses"] for rec in recs)


def test_unsupported_preferred_attributes_are_reported_not_invented(players):
    request = {**DM_REQUEST, "preferred_attributes": ["goals", "interceptions"]}
    result = recommend_players(request, players=players)

    assert result["ignored_attributes"] == ["interceptions"]


def with_extra_rows(players, *rows):
    """Append rows given as {logical name: value} dicts, using the dataset's column names."""
    col = config.COLUMNS
    extra = pd.DataFrame([{col[k]: v for k, v in row.items()} for row in rows])
    return pd.concat([players, extra], ignore_index=True)


CHEAP_YOUNG_DM = {
    "name": "Ghost", "age": 22, "position": "Defensive Midfield", "broad_position": "Midfield",
    "club": "Eastgate Athletic", "minutes_played": 3000, "goals": 9, "assists": 9, "market_value": 1_000_000,
}


def test_retired_players_are_not_recommended(players):
    # Last season was 2019: Transfermarkt still lists retired players under their old club.
    data = with_extra_rows(players, {**CHEAP_YOUNG_DM, "player_id": 99, "season": 2019})

    assert 99 not in player_ids(recommend_players(DM_REQUEST, players=data))


def test_rows_missing_key_data_are_skipped_not_crashed_on(players):
    data = with_extra_rows(
        players,
        {**CHEAP_YOUNG_DM, "player_id": 97, "season": 2024, "age": None},
        {**CHEAP_YOUNG_DM, "player_id": 98, "season": 2024, "club": None},
        {**CHEAP_YOUNG_DM, "player_id": 96, "season": 2024, "market_value": None},
    )

    result = recommend_players(DM_REQUEST, players=data)
    assert player_ids(result) == {12, 13, 19}


def test_valuation_model_gets_its_expected_inputs(players, monkeypatch):
    # Developer 2's model needs these exact keys, whatever Developer 1 names the columns.
    calls = []

    def fake_model(player_data):
        calls.append(player_data)
        return {"predicted_value": 1_000_000, "currency": "EUR", "model": "fake"}

    monkeypatch.setattr("recruitment.valuation._predict", fake_model)
    recommend_players(DM_REQUEST, players=players)

    lee = next(c for c in calls if c["age_at_season_start"] == 21)
    assert lee == {
        "age_at_season_start": 21, "minutes_played": 2600, "goals": 2, "assists": 3,
    }


def test_recommendations_prepare_forecast_data_once(players, monkeypatch):
    from recruitment import forecasting

    calls = []
    original = forecasting.season_table
    monkeypatch.setattr(forecasting, "season_table", lambda frame: calls.append(1) or original(frame))

    recommend_players({"club": "Northbridge FC", "position": "Centre-Forward", "budget": 1e9}, players)

    assert len(calls) == 1


def test_recommendations_show_market_value_and_predicted_development(players):
    result = recommend_players({"club": "Northbridge FC", "position": "Centre-Forward", "budget": 1e9}, players)

    first = result["recommendations"][0]
    assert {"market_value", "forecast_growth_pct"} <= set(first)


def test_predicted_value_uses_the_players_serving_valuation(monkeypatch):
    from recruitment import valuation

    monkeypatch.setattr(valuation, "_predict", lambda inputs: {"predicted_value": 3_000_000})
    monkeypatch.setattr(valuation, "value_player", lambda pid: {"predicted_value": 42_000_000.0})

    assert valuation.predicted_value({"player_id": 7, "market_value_in_eur": 1}) == 42_000_000
