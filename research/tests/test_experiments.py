"""Experiment configs, leak-free walk-forward training and reproducibility."""

import numpy as np
import pytest

from research import config
from research.experiments import experiment_id, normalize_config, run_experiment, training_rows
from research.tests.synthetic import synthetic_frame

FAST_XGB = {"model": "xgboost", "features": ["age_at_season_start", "goals", "previous_value"],
            "hyperparameters": {"n_estimators": 20, "max_depth": 2}}


@pytest.fixture(scope="module")
def data():
    return synthetic_frame()


def test_defaults_are_filled_and_previous_value_alias_resolves():
    cfg = normalize_config({"model": "xgboost", "features": ["goals", "previous_value"]})

    assert cfg["features"] == ["goals", "previous_market_value_in_eur"]
    assert cfg["test_seasons"] == config.WALK_FORWARD_SEASONS
    assert cfg["train_seasons"] == "all"
    assert cfg["hyperparameters"]["n_estimators"] == 100


@pytest.mark.parametrize("bad, reason", [
    ({"model": "neural_net", "features": ["goals"]}, "Unknown model"),
    ({"model": "xgboost", "features": ["shoe_size"]}, "Unknown feature"),
    ({"model": "xgboost", "features": ["goals"], "hyperparameters": {"depth": 3}}, "Unknown hyperparameter"),
    ({"model": "xgboost", "features": ["goals"], "hyperparameters": {"n_estimators": 10**6}}, "between"),
    ({"model": "xgboost", "features": ["goals"], "test_seasons": ["2024/25", "2023/24", "2022/23"]}, "reserved"),
    ({"model": "xgboost", "features": ["goals"], "test_seasons": ["2023/24", "2022/23"]}, "at least 3"),
    ({"model": "xgboost", "features": ["goals"], "train_seasons": ["2024/25"]}, "final season"),
    ({"model": "previous_value", "position_specific": True}, "learning model"),
    ({"model": "xgboost", "features": ["goals"], "target": "x"}, "Unknown config field"),
])
def test_invalid_configs_are_rejected_with_a_reason(bad, reason):
    with pytest.raises(ValueError, match=reason):
        normalize_config(bad)


def test_same_config_same_id_and_different_config_different_id():
    a = normalize_config({"model": "xgboost", "features": ["goals", "assists"]})
    b = normalize_config({"model": "xgboost", "features": ["assists", "goals"]})
    c = normalize_config({"model": "random_forest", "features": ["goals", "assists"]})

    assert experiment_id(a) == experiment_id(b) != experiment_id(c)


@pytest.mark.parametrize("test_season", config.WALK_FORWARD_SEASONS + [config.FINAL_SEASON])
def test_training_never_uses_information_after_the_prediction_date(data, test_season):
    train = training_rows(data, test_season, "all")
    cutoff = data.loc[data["season"] == test_season, "feature_cutoff_date"].min()

    assert not train.empty
    assert (train["season"] < test_season).all()
    assert (train["valuation_date"] <= cutoff).all()
    assert config.FINAL_SEASON not in set(train["season"])


def test_recent_season_window_limits_training(data):
    train = training_rows(data, "2023/24", 2)

    assert set(train["season"]) <= {"2021/22", "2022/23"}


def test_walk_forward_covers_each_test_season_and_keeps_final_separate(data):
    run = run_experiment(FAST_XGB, data)

    assert set(run.predictions["season"]) == set(config.WALK_FORWARD_SEASONS)
    assert set(run.final_predictions["season"]) == {config.FINAL_SEASON}
    assert (run.predictions["predicted"] >= 0).all()


def test_runs_are_reproducible(data):
    first, second = run_experiment(FAST_XGB, data), run_experiment(FAST_XGB, data)

    np.testing.assert_array_equal(first.predictions["predicted"], second.predictions["predicted"])
    assert first.id == second.id


def test_previous_value_model_predicts_the_last_known_value(data):
    run = run_experiment({"model": "previous_value"}, data)
    expected = data.loc[run.predictions["row_id"], "previous_market_value_in_eur"].to_numpy()

    np.testing.assert_allclose(run.predictions["predicted"], expected)


def test_position_specific_model_runs_and_differs_from_pooled(data):
    pooled = run_experiment({**FAST_XGB}, data)
    split = run_experiment({**FAST_XGB, "position_specific": True}, data)

    assert len(split.predictions) == len(pooled.predictions)
    assert pooled.id != split.id


def test_record_contains_config_metrics_breakdowns_and_final_holdout(data):
    record = run_experiment({"model": "previous_value"}, data).to_record()

    assert record["walk_forward"]["mae_eur"] > 0
    assert set(record["walk_forward"]["per_season"]) == set(config.WALK_FORWARD_SEASONS)
    assert record["final_holdout"]["season"] == config.FINAL_SEASON
    assert set(record["breakdowns"]) == {"position", "value_range", "age_band", "league"}
