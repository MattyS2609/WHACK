"""API tests for the research endpoints, on synthetic data in a temporary folder."""

import json

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.routes import assistant as assistant_routes
from backend.routes import research as routes
from research import config
from research.run import run_research
from research.tests.synthetic import synthetic_frame

DATA = synthetic_frame(players=40)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "EXPERIMENTS_DIR", tmp_path / "experiments")
    monkeypatch.setattr(config, "SUBMITTED_DIR", tmp_path / "hypotheses")
    monkeypatch.setattr(config, "REPORT_JSON", tmp_path / "reports" / "latest.json")
    monkeypatch.setattr(config, "REPORT_MD", tmp_path / "reports" / "latest.md")
    app.dependency_overrides[routes.get_research_data] = lambda: DATA
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_report_is_404_until_research_has_run(client):
    response = client.get("/research/report")

    assert response.status_code == 404
    assert "research.run" in response.json()["detail"]


def test_report_returns_results_in_the_agreed_shape(client):
    run_research(data=DATA)
    body = client.get("/research/report").json()

    assert [r["id"] for r in body["results"]] == ["H1", "H2", "H3", "H4", "H5"]
    first = body["results"][0]
    for field in ["question", "baseline_mae", "challenger_mae", "improvement_eur", "ci_95",
                  "seasons_won", "p_adjusted", "verdict", "explanation"]:
        assert field in first


def test_hypotheses_and_experiments_are_listed(client):
    run_research(data=DATA)

    assert [h["id"] for h in client.get("/research/hypotheses").json()][:5] == ["H1", "H2", "H3", "H4", "H5"]
    experiments = client.get("/research/experiments").json()
    assert len(experiments) == 6 and all("config" in e and "walk_forward" in e for e in experiments)


def test_assistant_style_hypothesis_runs_and_joins_the_report(client):
    run_research(data=DATA)
    # The shape Developer 4's assistant proposes.
    hypothesis = {"id": "assistant-1", "question": "Do goals and assists beat the previous value?",
                  "baseline": {"model": "previous_value", "features": ["previous_value"]},
                  "challenger": {"model": "xgboost", "features": ["goals", "assists", "previous_value"],
                                 "hyperparameters": {"n_estimators": 30}},
                  "submitted_by": "assistant"}
    response = client.post("/research/run", json=hypothesis)

    assert response.status_code == 200
    assert response.json()["verdict"] in {"real", "lucky", "rejected", "inconclusive"}
    assert "assistant-1" in [r["id"] for r in client.get("/research/report").json()["results"]]
    assert "assistant-1" in [h["id"] for h in client.get("/research/hypotheses").json()]


def test_reset_archives_submitted_hypotheses_and_clears_active_report(client):
    run_research(data=DATA)
    hypothesis = {"id": "assistant-reset", "question": "Reset me",
                  "baseline": {"model": "previous_value"},
                  "challenger": {"model": "xgboost", "features": ["previous_value", "goals"]},
                  "submitted_by": "assistant"}
    assert client.post("/research/run", json=hypothesis).status_code == 200

    response = client.post("/research/reset")

    assert response.status_code == 200
    body = response.json()
    assert body["archived_count"] == 1
    assert body["history_path"]
    assert "assistant-reset" not in [r["id"] for r in body["report"]["results"]]
    assert [r["id"] for r in client.get("/research/report").json()["results"]] == ["H1", "H2", "H3", "H4", "H5"]
    assert not list(config.SUBMITTED_DIR.glob("*.json"))
    assert (config.RESEARCH_DIR / body["history_path"] / "assistant-reset.json").is_file()


def test_assistant_replaces_a_proposal_identical_to_its_baseline(client, monkeypatch):
    monkeypatch.setattr(assistant_routes, "_llm", lambda data, label, **kwargs: json.dumps({"hypotheses": [{
        "question": "Same as baseline?", "baseline_model": "previous_value", "baseline_features": ["previous_value"],
        "challenger_model": "previous_value", "challenger_features": ["previous_value"]}]}))

    response = client.post("/assistant/hypotheses", json={"data": {
        "count": 1, "model": "xgboost", "features": ["previous_value", "age_at_season_start"]}})

    assert response.status_code == 200
    proposal = response.json()["hypotheses"][0]
    assert proposal["challenger"] == {"model": "xgboost", "features": ["previous_value", "age_at_season_start"]}


def test_assistant_proposes_several_distinct_hypotheses(client, monkeypatch):
    monkeypatch.setattr(assistant_routes, "_llm", lambda data, label, **kwargs: (_ for _ in ()).throw(
        assistant_routes.LLMUnavailable("offline")))

    proposals = client.post("/assistant/hypotheses", json={"data": {"count": 3}}).json()["hypotheses"]

    assert len(proposals) == 3
    assert len({p["id"] for p in proposals}) == 3
    assert len({json.dumps([p["baseline"], p["challenger"]], sort_keys=True) for p in proposals}) == 3


def test_run_batch_endpoint_tests_every_hypothesis(client):
    run_research(data=DATA)
    batch = [{"id": f"B{i}", "question": "q", "baseline": {"model": "previous_value"},
              "challenger": {"model": "xgboost", "features": ["previous_value", feature]}}
             for i, feature in enumerate(["goals", "assists"])]

    response = client.post("/research/run-batch", json={"hypotheses": batch})

    assert response.status_code == 200
    assert [r["id"] for r in response.json()["results"]] == ["B0", "B1"]
    assert client.post("/research/run-batch", json={"hypotheses": []}).status_code == 422


@pytest.mark.parametrize("bad, phrase", [
    ({"id": "x", "question": "q", "baseline": {"model": "previous_value"}, "challenger": {"model": "gpt"}}, "Unknown model"),
    ({"id": "x", "question": "q", "baseline": {"model": "previous_value"},
      "challenger": {"model": "xgboost", "features": ["wage"]}}, "Unknown feature"),
    ({"id": "H1", "question": "q", "baseline": {"model": "previous_value"}, "challenger": {"model": "median"}}, "built-in"),
])
def test_invalid_hypotheses_are_422_with_a_reason(client, bad, phrase):
    response = client.post("/research/run", json=bad)

    assert response.status_code == 422
    assert phrase in response.json()["detail"]


def test_combine_reports_why_no_combination_is_possible(client):
    run_research(data=DATA)

    body = client.post("/research/combine").json()

    assert body["result"] is None
    assert body["reason"]


def test_combine_tests_the_proposed_combination_and_adds_it_to_the_report(client, monkeypatch):
    import research.run as run_module

    run_research(data=DATA)
    hypothesis = {"id": "combo-test", "question": "Combined?", "baseline": {"model": "previous_value"},
                  "challenger": {"model": "xgboost", "features": ["previous_value", "goals", "assists"]},
                  "submitted_by": "combination"}
    monkeypatch.setattr(run_module, "propose_combination",
                        lambda results: {"hypothesis": hypothesis, "parents": ["A1", "A2"], "reason": "test"})

    body = client.post("/research/combine").json()

    assert body["parents"] == ["A1", "A2"]
    assert body["result"]["id"] == "combo-test"
    assert body["beats_best_parent"] == (body["result"]["verdict"] == "real")
    assert "combo-test" in [r["id"] for r in client.get("/research/report").json()["results"]]
