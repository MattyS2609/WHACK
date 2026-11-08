"""Running several submitted hypotheses together: one save, one Holm correction."""

import json

import pytest

from research import config
from research.run import run_batch, run_research
from research.tests.synthetic import synthetic_frame


@pytest.fixture
def outputs(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "EXPERIMENTS_DIR", tmp_path / "experiments")
    monkeypatch.setattr(config, "SUBMITTED_DIR", tmp_path / "hypotheses")
    monkeypatch.setattr(config, "REPORT_JSON", tmp_path / "reports" / "latest.json")
    monkeypatch.setattr(config, "REPORT_MD", tmp_path / "reports" / "latest.md")
    return tmp_path


@pytest.fixture(scope="module")
def data():
    return synthetic_frame(players=40)


def _hypothesis(hid, features):
    return {"id": hid, "question": f"Does {hid} help?", "baseline": {"model": "previous_value"},
            "challenger": {"model": "xgboost", "features": features}, "submitted_by": "assistant"}


BATCH = [_hypothesis("A1", ["previous_value", "goals"]), _hypothesis("A2", ["previous_value", "assists"]),
         _hypothesis("A3", ["previous_value", "age_at_season_start"])]


def test_batch_results_join_the_report_under_one_holm_correction(outputs, data):
    run_research(data=data)

    results = run_batch(BATCH, data=data)

    assert [r["id"] for r in results] == ["A1", "A2", "A3"]
    saved = json.loads(config.REPORT_JSON.read_text())["results"]
    assert {"H1", "A1", "A2", "A3"} <= {r["id"] for r in saved}
    assert all(f"across {len(saved)} hypotheses" in r["explanation"] for r in saved if r["verdict"] == "real")
    assert len(list(config.SUBMITTED_DIR.glob("A*.json"))) == 3


def test_batch_rejects_repeated_ids_and_oversized_batches(outputs, data):
    with pytest.raises(ValueError, match="more than once"):
        run_batch([BATCH[0], BATCH[0]], data=data)
    with pytest.raises(ValueError, match="at most"):
        run_batch([_hypothesis(f"B{i}", ["previous_value", "goals"]) for i in range(config.MAX_BATCH + 1)], data=data)


def test_one_invalid_hypothesis_rejects_the_whole_batch_before_anything_runs(outputs, data):
    bad = {**BATCH[1], "challenger": {"model": "gpt"}}

    with pytest.raises(ValueError, match="A2"):
        run_batch([BATCH[0], bad], data=data)
    assert not config.SUBMITTED_DIR.exists()


def test_a_configuration_already_in_the_report_is_not_rerun(outputs, data):
    report = run_research(data=data)
    h3 = next(r for r in report["results"] if r["id"] == "H3")
    again = {"id": "D1", "question": "XGBoost vs Random Forest again?", "baseline": h3["baseline"],
             "challenger": h3["challenger"]}

    result = run_batch([again], data=data)[0]

    assert result["duplicate_of"] == "H3" and result["requested_id"] == "D1"
    assert "D1" not in {r["id"] for r in json.loads(config.REPORT_JSON.read_text())["results"]}


def test_a_batch_cannot_test_one_configuration_twice(outputs, data):
    twin = {**BATCH[0], "id": "A1-twin"}

    with pytest.raises(ValueError, match="same configuration as A1"):
        run_batch([BATCH[0], twin], data=data)


def test_every_result_records_its_data_snapshot_and_the_report_is_consistent(outputs, data):
    run_research(data=data)
    run_batch(BATCH, data=data)

    saved = json.loads(config.REPORT_JSON.read_text())
    model_results = [r for r in saved["results"] if r.get("source") != "external"]
    assert len({r["data_fingerprint"] for r in model_results}) == 1
    assert saved["consistency"]["ok"], saved["consistency"]
