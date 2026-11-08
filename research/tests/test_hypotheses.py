"""Hypotheses end to end on synthetic data: verdicts follow the evidence."""

import pytest

from research.hypotheses import BUILTIN_HYPOTHESES, finalize, normalize_hypothesis, run_hypotheses
from research.tests.synthetic import synthetic_frame

FAST = {"n_estimators": 30, "max_depth": 3}


@pytest.fixture(scope="module")
def data():
    return synthetic_frame(players=80)


def test_builtin_hypotheses_cover_the_briefs_five_questions_and_are_valid():
    assert [h["id"] for h in BUILTIN_HYPOTHESES] == ["H1", "H2", "H3", "H4", "H5"]
    for hypothesis in BUILTIN_HYPOTHESES:
        normalize_hypothesis(hypothesis)


@pytest.mark.parametrize("bad, reason", [
    ({"id": "bad id!", "question": "q", "baseline": {"model": "median"}, "challenger": {"model": "previous_value"}}, "id must"),
    ({"id": "X1", "question": "", "baseline": {"model": "median"}, "challenger": {"model": "previous_value"}}, "question"),
    ({"id": "X1", "question": "q", "metric": "r2", "baseline": {"model": "median"}, "challenger": {"model": "previous_value"}}, "metric"),
    ({"id": "X1", "question": "q", "baseline": {"model": "median"}, "challenger": {"model": "magic"}}, "challenger: Unknown model"),
    ({"id": "X1", "question": "q", "baseline": {"model": "median"}, "challenger": {"model": "median"}}, "identical"),
    ({"id": "X1", "question": "q", "baseline": {"model": "median"},
      "challenger": {"model": "previous_value", "test_seasons": ["2021/22", "2022/23", "2023/24"]}}, "same test seasons"),
])
def test_invalid_hypotheses_are_rejected_with_a_reason(bad, reason):
    with pytest.raises(ValueError, match=reason):
        normalize_hypothesis(bad)


def run_one(data, baseline, challenger):
    hypothesis = {"id": "T", "question": "test", "baseline": baseline, "challenger": challenger}
    results, _ = run_hypotheses([hypothesis], data)
    return finalize(results)[0]


def test_a_strong_real_effect_is_judged_real(data):
    # Values follow the previous value closely; a median guess ignores it.
    result = run_one(data, {"model": "median"}, {"model": "previous_value"})

    assert result["verdict"] == "real"
    assert result["improvement_eur"] > 0 and result["ci_95"][0] > 0
    assert result["seasons_won"] == "4/4"


def test_a_feature_with_no_real_signal_is_not_judged_real():
    noise_only = synthetic_frame(players=80, goal_effect=0.0)  # goals carry no information
    without = {"model": "xgboost", "features": ["age_at_season_start", "previous_value"], "hyperparameters": FAST}
    with_goals = {**without, "features": ["age_at_season_start", "previous_value", "goals"]}

    assert run_one(noise_only, without, with_goals)["verdict"] != "real"


def test_a_worse_challenger_is_reported_as_a_loss(data):
    result = run_one(data, {"model": "previous_value"}, {"model": "median"})

    assert result["verdict"] == "rejected"
    assert result["p_value_reverse"] < 0.05
    assert result["outcome"] == "baseline_better"
    assert result["improvement_eur"] < 0


def test_result_has_the_agreed_fields_and_final_holdout_is_separate(data):
    result = run_one(data, {"model": "median"}, {"model": "previous_value"})

    for field in ["id", "question", "baseline_mae", "challenger_mae", "improvement_eur", "ci_95",
                  "seasons_won", "p_value", "p_adjusted", "verdict", "explanation",
                  "baseline_rmse", "challenger_rmse", "per_season", "final_holdout"]:
        assert field in result
    assert result["final_holdout"]["season"] == "2024/25"
    assert "2024/25" not in {s["season"] for s in result["per_season"]}


def test_shared_experiments_are_run_once(data):
    first = {"id": "A", "question": "a", "baseline": {"model": "median"}, "challenger": {"model": "previous_value"}}
    second = {"id": "B", "question": "b", "baseline": {"model": "previous_value"},
              "challenger": {"model": "xgboost", "features": ["previous_value"], "hyperparameters": FAST}}
    _, runs = run_hypotheses([first, second], data)

    assert len(runs) == 3


def test_holm_correction_spans_all_hypotheses(data):
    hypotheses = [{"id": f"N{i}", "question": "q", "baseline": {"model": "median"},
                   "challenger": {"model": "previous_value"}} for i in range(3)]
    results, _ = run_hypotheses(hypotheses, data)
    judged = finalize(results)

    assert all(r["p_adjusted"] >= r["p_value"] for r in judged)
    assert "3 hypotheses" in judged[0]["explanation"]
