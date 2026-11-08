"""Full research run on synthetic data: experiments, report files and submitted hypotheses."""

import json

import pytest

from research import config
from research.run import run_research, run_submitted
from research.tests.synthetic import synthetic_frame


@pytest.fixture
def outputs(tmp_path, monkeypatch):
    """Send every research output to a temporary folder."""
    monkeypatch.setattr(config, "EXPERIMENTS_DIR", tmp_path / "experiments")
    monkeypatch.setattr(config, "SUBMITTED_DIR", tmp_path / "hypotheses")
    monkeypatch.setattr(config, "REPORT_JSON", tmp_path / "reports" / "latest.json")
    monkeypatch.setattr(config, "REPORT_MD", tmp_path / "reports" / "latest.md")
    return tmp_path


@pytest.fixture(scope="module")
def data():
    return synthetic_frame(players=60)


def test_full_run_writes_report_experiments_and_markdown(outputs, data):
    report = run_research(data=data)

    saved = json.loads(config.REPORT_JSON.read_text())
    assert [r["id"] for r in saved["results"]] == ["H1", "H2", "H3", "H4", "H5"]
    assert sum(saved["summary"].values()) == 5
    assert all(r["verdict"] in {"real", "lucky", "rejected", "inconclusive"} for r in saved["results"])
    assert len(list(config.EXPERIMENTS_DIR.glob("exp-*.json"))) == 6  # H1-H5 share experiments
    assert report["best_model"]["breakdowns"]["position"]
    assert report["best_model"]["feature_importance"]
    assert "final season was not used" in report["best_model"]["selected_by"]

    markdown = config.REPORT_MD.read_text()
    assert "| ID | Question | Verdict |" in markdown and "## Limitations" in markdown


def test_experiment_files_hold_config_results_and_importance(outputs, data):
    run_research(data=data)
    record = json.loads(next(config.EXPERIMENTS_DIR.glob("exp-*.json")).read_text())

    assert {"id", "config", "walk_forward", "final_holdout", "breakdowns", "feature_importance"} <= set(record)


def test_submitted_hypothesis_joins_the_report_and_the_holm_correction(outputs, data):
    run_research(data=data)
    result = run_submitted({"id": "assistant-1", "question": "Does a median guess beat the previous value?",
                            "baseline": {"model": "previous_value"}, "challenger": {"model": "median"},
                            "submitted_by": "assistant"}, data=data)

    report = json.loads(config.REPORT_JSON.read_text())
    assert [r["id"] for r in report["results"]][-1] == "assistant-1"
    assert result["outcome"] == "baseline_better"
    assert result["submitted_by"] == "assistant"
    assert all(r["p_adjusted"] >= r["p_value"] for r in report["results"])
    assert (config.SUBMITTED_DIR / "assistant-1.json").is_file()


def test_resubmitting_the_same_id_replaces_it(outputs, data):
    run_research(data=data)
    hypothesis = {"id": "X1", "question": "q", "baseline": {"model": "previous_value"}, "challenger": {"model": "median"}}
    run_submitted(hypothesis, data=data)
    run_submitted(hypothesis, data=data)

    ids = [r["id"] for r in json.loads(config.REPORT_JSON.read_text())["results"]]
    assert ids.count("X1") == 1


def test_builtin_ids_cannot_be_overwritten(outputs, data):
    with pytest.raises(ValueError, match="built-in"):
        run_submitted({"id": "H1", "question": "q", "baseline": {"model": "previous_value"},
                       "challenger": {"model": "median"}}, data=data)
