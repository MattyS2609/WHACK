from research.combine import propose_combination

SEASONS = ["2020/21", "2021/22", "2022/23", "2023/24"]
HYPER = {"learning_rate": 0.05, "log_target": False, "max_depth": 4, "n_estimators": 100}


def _config(model, features):
    return {"model": model, "features": features, "hyperparameters": HYPER if model == "xgboost" else {},
            "position_specific": False, "train_seasons": "all", "test_seasons": SEASONS}


def _result(rid, features, improvement, verdict="real", model="xgboost", baseline=None, outcome="challenger_better"):
    return {"id": rid, "verdict": verdict, "outcome": outcome, "improvement_eur": improvement,
            "challenger_mae": 1_000_000 - improvement,
            "baseline": baseline or _config("median", []), "challenger": _config(model, features)}


AGE = _result("A1", ["previous_market_value_in_eur", "age_at_season_start"], 300_000)
GOALS = _result("A2", ["previous_market_value_in_eur", "goals"], 200_000)


def test_merges_the_features_of_the_best_real_hypotheses_and_tests_against_the_strongest_parent():
    proposal = propose_combination([GOALS, AGE])

    hypothesis = proposal["hypothesis"]
    assert proposal["parents"] == ["A1", "A2"]
    assert hypothesis["challenger"]["features"] == ["previous_market_value_in_eur", "age_at_season_start", "goals"]
    assert hypothesis["baseline"] == AGE["challenger"]  # must beat the best parent, not just a heuristic
    assert hypothesis["id"].startswith("combo-") and "A1" in hypothesis["question"]


def test_lucky_and_losing_hypotheses_are_not_combined():
    lucky = _result("A3", ["minutes_played"], 900_000, verdict="lucky")
    worse = _result("A4", ["assists"], -50_000, verdict="inconclusive", outcome="baseline_better")

    proposal = propose_combination([AGE, lucky, worse])

    assert proposal["hypothesis"] is None
    assert "at least two" in proposal["reason"]


def test_parents_with_the_same_features_add_nothing():
    same = _result("A5", ["age_at_season_start", "previous_market_value_in_eur"], 100_000,
                   baseline=_config("random_forest", ["goals"]))

    proposal = propose_combination([AGE, same])

    assert proposal["hypothesis"] is None
    assert "no new features" in proposal["reason"]


def test_an_already_tested_combination_is_not_repeated():
    first = propose_combination([AGE, GOALS])["hypothesis"]
    tested = {
        **_result(first["id"], list(reversed(first["challenger"]["features"])), 10_000,
                  verdict="inconclusive", outcome="no_clear_difference"),
        "baseline": {**first["baseline"], "features": list(reversed(first["baseline"]["features"]))},
    }

    proposal = propose_combination([AGE, GOALS, tested])

    assert proposal["hypothesis"] is None
    assert first["id"] in proposal["reason"]


def test_results_without_configurations_are_ignored():
    external = {"id": "R1-forecast", "verdict": "real", "outcome": "challenger_better", "improvement_eur": 1}

    assert propose_combination([external, AGE])["hypothesis"] is None
