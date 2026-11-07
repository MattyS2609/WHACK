"""Behaviour tests for recommend_players(). Remove the skip marks as each step is built."""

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


@pytest.mark.skip(reason="step 2: filtering not built yet")
def test_every_recommendation_meets_position_age_and_budget(players):
    result = recommend_players(DM_REQUEST, players=players)

    assert result["recommendations"], "expected at least one candidate"
    for rec in result["recommendations"]:
        assert rec["age"] <= DM_REQUEST["max_age"]
        assert rec["predicted_value"] <= DM_REQUEST["budget"]


@pytest.mark.skip(reason="step 2: filtering not built yet")
def test_does_not_recommend_the_clubs_own_players(players):
    result = recommend_players(DM_REQUEST, players=players)

    assert all(rec["club"] != DM_REQUEST["club"] for rec in result["recommendations"])


@pytest.mark.skip(reason="step 3: scoring not built yet")
def test_recommendations_are_ranked_by_score_between_0_and_100(players):
    result = recommend_players(DM_REQUEST, players=players)
    scores = [rec["suitability_score"] for rec in result["recommendations"]]

    assert scores == sorted(scores, reverse=True)
    assert all(0 <= s <= 100 for s in scores)
