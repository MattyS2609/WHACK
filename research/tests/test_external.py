import copy
import json

import pytest

from research import config
from research.external import normalize_external_result
from research.hypotheses import finalize
from research.report import build_report, write_report
from research.run import external_results, record_external_result
from research.run import run_research, run_submitted
from research.tests.synthetic import synthetic_frame


def comparison(id="R1-forecast", p=0.02):
    return {"id": id, "question": "Does the challenger help?", "metric": "mae",
            "baseline_label": "unchanged value", "challenger_label": "historical comparables",
            "improvement_eur": 100, "ci_95": [50, 150], "p_value": p,
            "p_value_method": "One-sided paired permutation, grouped by player, 2000 draws, seed 42",
            "per_season": [{"season": s, "improvement_eur": 100, "observations": 20}
                           for s in config.WALK_FORWARD_SEASONS]}


@pytest.fixture
def outputs(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "REPORTS_DIR", tmp_path)
    monkeypatch.setattr(config, "REPORT_JSON", tmp_path / "latest.json")
    monkeypatch.setattr(config, "REPORT_MD", tmp_path / "latest.md")
    monkeypatch.setattr(config, "SUBMITTED_DIR", tmp_path / "hypotheses")
    monkeypatch.setattr(config, "EXPERIMENTS_DIR", tmp_path / "experiments")
    write_report(build_report([], [], {"rows": 0, "players": 0}))


def test_record_persists_both_metrics_and_rejudges_all_results(outputs):
    first = record_external_result(comparison())
    assert first["verdict"] == "real"
    second = comparison("R2-recommendations", .04)
    second["metric"] = "mean_value_change_eur"
    record_external_result(second)
    report = json.loads(config.REPORT_JSON.read_text())
    assert [r["p_adjusted"] for r in report["results"]] == [.04, .04]
    assert all(r["seasons_won"] == "4/4" for r in report["results"])
    assert len(external_results()) == 2
    record_external_result(comparison())
    assert len(json.loads(config.REPORT_JSON.read_text())["results"]) == 2
    assert finalize(external_results())[0]["p_adjusted"] == .04
    assert "mean_value_change_eur" in config.REPORT_MD.read_text()


def test_external_evidence_survives_full_rerun_and_joins_native_holm(outputs):
    record_external_result(comparison())
    report = run_research(data=synthetic_frame(players=8), hypotheses=[{
        "id": "A1", "question": "Does previous value help?",
        "baseline": {"model": "median"}, "challenger": {"model": "previous_value"},
    }])
    assert {r["id"] for r in report["results"]} == {"A1", "R1-forecast"}
    from research.statistics import holm
    assert [r["p_adjusted"] for r in report["results"]] == holm([r["p_value"] for r in report["results"]])
    assert report["best_model"] is not None
    with pytest.raises(ValueError, match="external"):
        run_submitted({"id": "R1-forecast", "question": "collision",
                       "baseline": {"model": "median"}, "challenger": {"model": "previous_value"}})


@pytest.mark.parametrize("field,value", [
    ("id", "../bad"), ("id", "H1"), ("metric", "accuracy"),
    ("improvement_eur", float("nan")), ("improvement_eur", True),
    ("improvement_eur", 500), ("ci_95", [150, 50]), ("ci_95", [0]),
    ("p_value", -1), ("p_value", float("inf")), ("p_value", 1.1),
    ("p_value_method", ""), ("per_season", []), ("verdict", "real"),
])
def test_malformed_results_do_not_mutate_report(outputs, field, value):
    raw = comparison()
    raw[field] = value
    before = config.REPORT_JSON.read_bytes()
    with pytest.raises(ValueError):
        record_external_result(raw)
    assert config.REPORT_JSON.read_bytes() == before
    assert not external_results()


@pytest.mark.parametrize("mutation", ["duplicate", "final", "zero", "boolean", "missing"])
def test_invalid_season_evidence(mutation):
    raw = copy.deepcopy(comparison())
    row = raw["per_season"][0]
    if mutation == "duplicate": row["season"] = raw["per_season"][1]["season"]
    if mutation == "final": row["season"] = config.FINAL_SEASON
    if mutation == "zero": row["observations"] = 0
    if mutation == "boolean": row["observations"] = True
    if mutation == "missing": del row["improvement_eur"]
    with pytest.raises(ValueError):
        normalize_external_result(raw)
