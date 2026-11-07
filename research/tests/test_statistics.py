"""Real-or-lucky statistics and the verdict rule."""

import numpy as np
import pytest

from research.statistics import holm, judge, paired_bootstrap_ci, seasons_needed, shuffled_target_p_value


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


def _chance_inputs(challenger_is_perfect):
    rng = np.random.default_rng(3)
    actual = rng.uniform(1e6, 2e7, 400)
    baseline = actual * rng.uniform(0.5, 1.5, 400)
    challenger = actual.copy() if challenger_is_perfect else baseline.copy()
    seasons = np.repeat(["2020/21", "2021/22", "2022/23", "2023/24"], 100)
    return actual, baseline, challenger, seasons


def test_a_genuinely_better_challenger_beats_shuffled_targets():
    p, _ = shuffled_target_p_value(*_chance_inputs(True), permutations=500)
    assert p < 0.01


def test_an_identical_challenger_is_indistinguishable_from_chance():
    p, chance_mean = shuffled_target_p_value(*_chance_inputs(False), permutations=500)
    assert p == pytest.approx(1.0)
    assert chance_mean == pytest.approx(0.0)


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
