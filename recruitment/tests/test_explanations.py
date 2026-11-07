"""Behaviour tests for explain(): strengths and weaknesses built from real numbers."""

import pandas as pd

from recruitment.scoring import explain, score_candidates


def make_pool(*rows):
    """Build players from (player_id, age, minutes, goals, assists, predicted_value) tuples."""
    columns = ["player_id", "age", "minutes_played", "goals", "assists", "predicted_value"]
    df = pd.DataFrame(rows, columns=columns)
    return df.assign(market_value=df["predicted_value"], position="Defensive Midfield")


POOL = make_pool(
    (1, 20, 3000, 15, 5, 5e6),    # star: top output, ever-present, young, cheap
    (2, 32, 600, 0, 0, 30e6),     # struggling: no output, few minutes, old, expensive
    (3, 26, 2000, 4, 2, 10e6),
    (4, 26, 2200, 5, 2, 12e6),
    (5, 26, 1800, 3, 3, 9e6),
    (6, 26, 2400, 6, 1, 11e6),
)


def explain_player(player_id, requirements=None, pool=POOL):
    requirements = requirements or {}
    scored = score_candidates(pool, requirements, reference=pool)
    player = scored[scored["player_id"] == player_id].iloc[0].to_dict()
    return explain(player, requirements)


def mentions(lines, *fragments):
    return any(all(f.lower() in line.lower() for f in fragments) for line in lines)


def test_star_player_gets_a_strength_for_each_part_with_the_real_numbers():
    strengths, weaknesses = explain_player(1)

    assert mentions(strengths, "0.60", "per 90", "Defensive Midfield")
    assert mentions(strengths, "3,000 minutes")
    assert mentions(strengths, "€5.0m")
    assert mentions(strengths, "age 20")
    assert weaknesses == []


def test_struggling_player_gets_a_weakness_for_each_part_with_the_real_numbers():
    strengths, weaknesses = explain_player(2)

    assert mentions(weaknesses, "0.00", "per 90")
    assert mentions(weaknesses, "600 minutes")
    assert mentions(weaknesses, "€30.0m")
    assert mentions(weaknesses, "age 32")
    assert strengths == []


def test_low_minutes_are_flagged_as_a_small_sample():
    _, weaknesses = explain_player(2)

    assert mentions(weaknesses, "small sample", "600")


def test_cameo_rate_is_reported_truthfully_not_with_the_scoring_floor():
    # 1 goal in 90 minutes is 1.00 per 90 in reality, even though scoring treats it as 900 minutes.
    pool = make_pool((1, 26, 90, 1, 0, 10e6), (2, 26, 2700, 3, 0, 10e6))
    strengths, weaknesses = explain_player(1, pool=pool)

    assert not mentions(strengths + weaknesses, "0.10 per 90")
    assert mentions(weaknesses, "small sample", "90 minutes")


def test_average_player_gets_no_strengths_or_weaknesses():
    pool = make_pool((1, 26, 2400, 5, 3, 10e6), (2, 26, 2400, 5, 3, 10e6))

    assert explain_player(1, pool=pool) == ([], [])


def test_preferred_attribute_is_named_in_the_explanation():
    strengths, _ = explain_player(1, {"preferred_attributes": ["assists"]})

    assert mentions(strengths, "assists per 90")
    assert not mentions(strengths, "goals + assists")
