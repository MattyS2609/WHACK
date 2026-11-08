"""Real-or-lucky statistics and the verdict rule."""

import numpy as np
import pytest

from research.statistics import (holm, judge, paired_bootstrap_ci, paired_permutation_p_value, seasons_needed,
                                 shuffled_target_chance)


def test_holm_matches_the_textbook_example():
    assert holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])


def test_holm_never_lowers_a_p_value_and_caps_at_one():
    adjusted = holm([0.2, 0.5, 0.9])
    assert all(a >= p for a, p in zip(adjusted, [0.2, 0.5, 0.9]))
    assert max(adjusted) <= 1.0


def test_bootstrap_interval_of_a_constant_improvement_is_that_constant():
    players = np.repeat(np.arange(50), 3)
    assert paired_bootstrap_ci(np.full(150, 5.0), players) == pytest.approx((5.0, 5.0))


def test_bootstrap_interval_of_pure_noise_contains_zero():
    rng = np.random.default_rng(1)
    low, high = paired_bootstrap_ci(rng.normal(0, 1, 600), np.repeat(np.arange(200), 3))
    assert low < 0 < high


def test_seasons_needed_is_two_thirds_rounded_up():
    assert [seasons_needed(n) for n in (3, 4, 5, 6)] == [2, 3, 4, 4]


def test_a_consistently_better_challenger_has_a_small_p_value():
    rng = np.random.default_rng(3)
    improvement = rng.normal(50_000, 20_000, 600)
    assert paired_permutation_p_value(improvement, np.repeat(np.arange(200), 3), permutations=500) < 0.01


def test_a_worse_challenger_has_a_large_p_value():
    rng = np.random.default_rng(3)
    improvement = rng.normal(-50_000, 20_000, 600)
    assert paired_permutation_p_value(improvement, np.repeat(np.arange(200), 3), permutations=500) > 0.99


def test_identical_models_are_indistinguishable_from_chance():
    assert paired_permutation_p_value(np.zeros(300), np.arange(300), permutations=500) == pytest.approx(1.0)


def test_noise_is_rarely_significant():
    rng = np.random.default_rng(5)
    p_values = [paired_permutation_p_value(rng.normal(0, 1, 300), np.arange(300), permutations=200, seed=s)
                for s in range(200)]
    assert sum(p < 0.05 for p in p_values) / len(p_values) <= 0.10  # about 5% expected by chance


def test_chance_baseline_is_zero_for_identical_predictions():
    rng = np.random.default_rng(3)
    actual = rng.uniform(1e6, 2e7, 400)
    predictions = actual * rng.uniform(0.5, 1.5, 400)
    seasons = np.repeat(["2020/21", "2021/22", "2022/23", "2023/24"], 100)
    chance = shuffled_target_chance(actual, predictions, predictions.copy(), seasons, permutations=200)
    assert chance["mean_eur"] == pytest.approx(0.0)


def base_result(**overrides):
    result = {
        "improvement_eur": 300_000.0, "ci_95": [100_000.0, 500_000.0], "p_value": 0.001, "p_adjusted": 0.004,
        "seasons_won_count": 4, "test_seasons_count": 4,
        "baseline_label": "the baseline", "challenger_label": "the challenger",
    }
    return {**result, **overrides}


def test_all_checks_pass_is_real():
    judged = judge(base_result(), hypotheses_tested=5)
    assert judged["verdict"] == "real"
    assert judged["outcome"] == "challenger_better"
    assert judged["explanation"].startswith("Real:")


@pytest.mark.parametrize("failure, phrase", [
    ({"ci_95": [-50_000.0, 500_000.0]}, "includes zero"),
    ({"seasons_won_count": 2}, "won only 2/4"),
    ({"p_adjusted": 0.2}, "not significant"),
])
def test_better_on_average_but_failing_any_check_is_lucky_never_real(failure, phrase):
    judged = judge(base_result(**failure), hypotheses_tested=5)
    assert judged["verdict"] == "lucky"
    assert phrase in judged["explanation"]


def test_a_clearly_worse_challenger_is_reported_as_a_loss():
    judged = judge(base_result(improvement_eur=-400_000.0, ci_95=[-600_000.0, -200_000.0],
                               p_value=0.99, p_adjusted=1.0, seasons_won_count=0), hypotheses_tested=5)
    assert judged["verdict"] == "inconclusive"
    assert judged["outcome"] == "baseline_better"
    assert judged["explanation"].startswith("Not supported:")


def test_no_difference_is_inconclusive():
    judged = judge(base_result(improvement_eur=0.0, ci_95=[-1.0, 1.0], p_value=1.0, p_adjusted=1.0,
                               seasons_won_count=0), hypotheses_tested=5)
    assert judged["verdict"] == "inconclusive"
    assert judged["outcome"] == "no_clear_difference"


def clearly_worse(**overrides):
    return base_result(**{"improvement_eur": -400_000.0, "ci_95": [-600_000.0, -200_000.0], "p_value": 0.99,
                          "p_adjusted": 1.0, "seasons_won_count": 0, "p_value_reverse": 0.001,
                          "p_adjusted_reverse": 0.004, **overrides})


def test_a_clearly_worse_challenger_that_passes_the_reverse_checks_is_rejected():
    judged = judge(clearly_worse(), hypotheses_tested=5)

    assert judged["verdict"] == "rejected"
    assert judged["outcome"] == "baseline_better"
    assert judged["explanation"].startswith("Rejected:")
    assert "€400k" in judged["explanation"] and "4/4" in judged["explanation"]
    assert "Takeaway: keep the baseline" in judged["explanation"]


@pytest.mark.parametrize("failure", [
    {"p_adjusted_reverse": 0.2},                              # not significant after correction
    {"seasons_won_count": 2},                                 # baseline better in only 2/4 seasons
    {"ci_95": [-600_000.0, 50_000.0]},                        # interval reaches zero
    {"p_value_reverse": None, "p_adjusted_reverse": None},    # no reverse test (external results)
])
def test_rejected_needs_every_reverse_check(failure):
    assert judge(clearly_worse(**failure), hypotheses_tested=5)["verdict"] == "inconclusive"


def test_rejected_takeaway_names_the_features_that_did_not_help():
    configs = {"baseline": {"model": "previous_value", "features": []},
               "challenger": {"model": "xgboost", "features": ["previous_market_value_in_eur", "minutes_change"]},
               "baseline_label": "the previous-valuation baseline", "challenger_label": "XGBoost (2 features)"}

    judged = judge(clearly_worse(**configs), hypotheses_tested=5)

    assert "Takeaway: adding minutes change to the previous valuation made predictions worse" in judged["explanation"]


def test_finalize_adjusts_reverse_p_values_with_holm():
    from research.hypotheses import finalize

    judged = finalize([clearly_worse(p_value_reverse=0.01), clearly_worse(p_value_reverse=0.02),
                       base_result(p_value=0.5)])

    assert [r["p_adjusted_reverse"] for r in judged[:2]] == pytest.approx([0.02, 0.02])  # Holm over 2
    assert judged[2]["p_adjusted_reverse"] is None


def test_a_long_feature_list_is_summarised_in_the_takeaway():
    many = ["previous_market_value_in_eur", "goals", "assists", "minutes_played", "age_at_season_start"]
    configs = {"baseline": {"model": "previous_value", "features": []},
               "challenger": {"model": "xgboost", "features": many}}

    judged = judge(clearly_worse(**configs), hypotheses_tested=5)

    assert "Takeaway: adding the other 4 features to the previous valuation made predictions worse" in judged["explanation"]
