import copy

import pandas as pd

from research import config
from research.consistency import check, config_key, data_fingerprint
from research.statistics import holm

SEASONS = config.WALK_FORWARD_SEASONS


def _cfg(model, features=()):
    return {"model": model, "features": list(features), "hyperparameters": {}, "position_specific": False,
            "train_seasons": "all", "test_seasons": SEASONS}


def _result(rid, baseline, challenger, b_mae, c_mae, outcome, p=0.01):
    return {"id": rid, "baseline": baseline, "challenger": challenger, "baseline_mae": b_mae,
            "challenger_mae": c_mae, "improvement_eur": b_mae - c_mae, "outcome": outcome, "p_value": p,
            "data_fingerprint": "abc"}


def _report():
    prev, xgb, rf = _cfg("previous_value"), _cfg("xgboost", ["goals"]), _cfg("random_forest", ["goals"])
    results = [_result("A", prev, xgb, 100.0, 80.0, "challenger_better"),
               _result("B", rf, xgb, 120.0, 80.0, "challenger_better", p=0.04),
               {"id": "R1", "source": "external", "p_value": 0.2}]
    for result, adjusted in zip(results, holm([r["p_value"] for r in results])):
        result["p_adjusted"] = adjusted
    return results


def _failed(results):
    return {c["name"] for c in check(results)["checks"] if not c["passed"]}


def test_a_consistent_report_passes_every_check():
    outcome = check(_report())

    assert outcome["ok"] and len(outcome["checks"]) == 6


def test_non_standard_test_seasons_are_flagged():
    results = _report()
    results[0]["challenger"] = {**results[0]["challenger"], "test_seasons": SEASONS[:3]}

    assert "standard_test_seasons" in _failed(results)


def test_the_same_configuration_tested_twice_is_flagged():
    results = _report()
    results.append({**copy.deepcopy(results[0]), "id": "A-again"})

    assert "no_duplicate_configurations" in _failed(results)


def test_an_outcome_contradicting_the_errors_is_flagged():
    results = _report()
    results[0]["outcome"] = "baseline_better"

    assert "outcomes_match_errors" in _failed(results)


def test_a_shared_experiment_with_different_errors_is_flagged():
    results = _report()
    results[1]["challenger_mae"] = 85.0  # same xgboost config as A's challenger, different error
    results[1]["improvement_eur"] = 35.0

    assert "shared_experiments_agree" in _failed(results)


def test_mixed_data_snapshots_are_flagged():
    results = _report()
    results[1]["data_fingerprint"] = "different"

    assert "same_data_snapshot" in _failed(results)


def test_p_values_adjusted_outside_one_holm_family_are_flagged():
    results = _report()
    results[0]["p_adjusted"] = results[0]["p_value"]

    assert "single_holm_correction" in _failed(results)


def test_config_key_ignores_feature_order_and_fingerprint_tracks_data():
    first = config_key(_cfg("xgboost", ["a", "b"]), _cfg("median"))

    assert first == config_key(_cfg("xgboost", ["b", "a"]), _cfg("median"))
    frame = pd.DataFrame({"x": [1, 2]})
    assert data_fingerprint(frame) == data_fingerprint(frame.copy())
    assert data_fingerprint(frame) != data_fingerprint(frame.assign(x=[1, 3]))
