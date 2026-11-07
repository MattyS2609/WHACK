"""Behaviour tests for score_candidates()."""

import pandas as pd
import pytest

from recruitment.scoring import score_candidates


def make_candidates(*rows):
    """Build candidates from (player_id, age, minutes, goals, assists, predicted_value) tuples."""
    columns = ["player_id", "age", "minutes_played", "goals", "assists", "predicted_value"]
    df = pd.DataFrame(rows, columns=columns)
    return df.assign(market_value=df["predicted_value"])


def scores_by_id(scored, column):
    return dict(zip(scored["player_id"], scored[column]))


def test_more_goal_contributions_per_90_scores_higher_on_performance():
    scored = score_candidates(
        make_candidates((1, 24, 2700, 15, 5, 10e6), (2, 24, 2700, 3, 2, 10e6)), {}
    )

    perf = scores_by_id(scored, "performance")
    assert perf[1] > perf[2]


def test_a_cameo_goal_does_not_outrank_a_full_season_of_output():
    # Player 1: 1 goal in 90 minutes. Player 2: 15 goals in 2700 minutes (0.5 per 90).
    scored = score_candidates(
        make_candidates((1, 24, 90, 1, 0, 10e6), (2, 24, 2700, 15, 0, 10e6)), {}
    )

    perf = scores_by_id(scored, "performance")
    assert perf[2] > perf[1]


def test_same_output_for_less_money_is_better_value():
    scored = score_candidates(
        make_candidates((1, 24, 2700, 10, 5, 5e6), (2, 24, 2700, 10, 5, 20e6)), {}
    )

    vfm = scores_by_id(scored, "value_for_money")
    assert vfm[1] > vfm[2]


def test_younger_players_score_higher_on_age_potential():
    scored = score_candidates(
        make_candidates((1, 20, 2700, 5, 5, 10e6), (2, 27, 2700, 5, 5, 10e6), (3, 34, 2700, 5, 5, 10e6)), {}
    )

    age = scores_by_id(scored, "age_potential")
    assert age[1] == 100 and age[3] == 0 and 0 < age[2] < 100


def test_preferred_attribute_limits_performance_to_that_stat():
    # Player 1 scores goals, player 2 makes assists.
    candidates = make_candidates((1, 24, 2700, 12, 0, 10e6), (2, 24, 2700, 0, 12, 10e6))

    perf = scores_by_id(score_candidates(candidates, {"preferred_attributes": ["assists"]}), "performance")
    assert perf[2] > perf[1]


def test_identical_candidates_get_a_neutral_score():
    scored = score_candidates(
        make_candidates((1, 24, 2700, 5, 5, 10e6), (2, 24, 2700, 5, 5, 10e6)), {}
    )

    assert scored["performance"].tolist() == [50, 50]


def test_single_candidate_and_no_candidates_do_not_crash():
    one = score_candidates(make_candidates((1, 24, 2700, 5, 5, 10e6)), {})
    none = score_candidates(make_candidates(), {})

    assert 0 <= one["suitability_score"].iloc[0] <= 100
    assert none.empty


@pytest.mark.parametrize("weights", [{"performance": -1}, {k: 0 for k in ("performance", "tactical_fit", "value_for_money", "age_potential")}])
def test_invalid_weights_are_rejected(weights):
    with pytest.raises(ValueError):
        score_candidates(make_candidates((1, 24, 2700, 5, 5, 10e6)), {}, weights)


def test_score_does_not_depend_on_who_else_is_shortlisted():
    pool = make_candidates(
        (1, 24, 2700, 10, 5, 10e6), (2, 24, 2000, 2, 1, 4e6), (3, 24, 3000, 20, 8, 60e6), (4, 24, 1500, 4, 4, 8e6)
    )
    alone = score_candidates(pool[pool.player_id == 1], {}, reference=pool)
    with_others = score_candidates(pool[pool.player_id.isin([1, 2])], {}, reference=pool)

    assert alone["suitability_score"].iloc[0] == with_others["suitability_score"].iloc[0]


def test_near_identical_candidates_get_near_identical_scores_in_a_large_pool():
    # 20 players with spread-out output; two candidates almost the same.
    pool = make_candidates(*[(i, 24, 2700, i, 0, 10e6) for i in range(1, 21)])
    pair = make_candidates((101, 24, 2700, 10, 0, 10e6), (102, 24, 2650, 10, 0, 10e6))

    perf = score_candidates(pair, {}, reference=pool)["performance"]
    assert abs(perf.iloc[0] - perf.iloc[1]) < 10
