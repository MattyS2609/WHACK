"""Assistant endpoints with and without a reachable Ollama model."""

import json

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.routes import assistant

RESULT = {"id": "R1-forecast", "question": "Do forecasts beat value unchanged?", "verdict": "real",
          "explanation": "Real: forecasts beat the baseline by €319k per prediction.", "improvement_eur": 319234.5}


@pytest.fixture(autouse=True)
def nothing_tested_yet(monkeypatch):
    """Keep proposals independent of whatever the real research report already contains."""
    monkeypatch.setattr(assistant, "_tested_ids", lambda: set())


@pytest.fixture
def offline(monkeypatch):
    def unavailable(data, label, **kwargs):
        raise assistant.LLMUnavailable("Ollama is not running")

    monkeypatch.setattr(assistant, "_llm", unavailable)
    return TestClient(app)


def test_summary_falls_back_to_a_template_from_supplied_numbers(offline):
    body = offline.post("/assistant/summary", json={"data": RESULT}).json()

    assert body["source"] == "template"
    assert RESULT["explanation"] in body["text"]
    assert "Measured" in body["text"] and "Opinion" in body["text"]


def test_scouting_report_falls_back_to_a_template(offline):
    player = {"name": "Orkun Kökçü", "position": "Central Midfield", "age": 23, "predictedValue": 30000000,
              "stats": {"minutes_played": 3643, "goals": 11, "assists": 7}}

    body = offline.post("/assistant/scouting-report", json={"data": {"player": player, "club": "Arsenal FC"}}).json()

    assert body["source"] == "template"
    assert "Orkun Kökçü" in body["text"] and "3,643 minutes" in body["text"] and "€30.0m" in body["text"]


def test_hypothesis_falls_back_to_the_requested_configuration(offline):
    body = offline.post("/assistant/hypotheses", json={"data": {
        "model": "xgboost", "features": ["previous_value", "age_at_season_start"]}}).json()

    proposal = body["hypotheses"][0]
    assert body["source"] == "template"
    assert proposal["challenger"] == {"model": "xgboost", "features": ["previous_value", "age_at_season_start"]}


def test_different_configurations_get_different_ids(offline):
    def propose(features):
        return offline.post("/assistant/hypotheses", json={"data": {"model": "xgboost", "features": features}}) \
            .json()["hypotheses"][0]["id"]

    first, second = propose(["previous_value", "goals"]), propose(["previous_value", "assists"])

    assert first != second
    assert first.startswith("assistant-xgboost-") and len(first) <= 40
    assert propose(["goals", "previous_value"]) == first  # same configuration, same id


def test_summary_uses_ollama_when_available(monkeypatch):
    monkeypatch.setattr(assistant, "_llm", lambda data, label, **kwargs: "Model text")

    body = TestClient(app).post("/assistant/summary", json={"data": RESULT}).json()

    assert body == {"text": "Model text", "source": "ollama"}


def test_batch_summary_template_lists_every_result(offline):
    second = {**RESULT, "id": "A2", "verdict": "lucky", "explanation": "Lucky: looked better, but CI crosses zero."}

    text = offline.post("/assistant/summary", json={"data": {"results": [RESULT, second]}}).json()["text"]

    assert "R1-forecast" in text and "A2" in text and second["explanation"] in text
    assert "1 real, 1 lucky, 0 rejected, 0 inconclusive" in text


def _model_reply(*items):
    return json.dumps({"hypotheses": [
        {"question": q, "baseline_model": bm, "baseline_features": bf, "challenger_model": cm, "challenger_features": cf}
        for q, bm, bf, cm, cf in items]})


def test_ollama_proposals_are_used_first_and_counted(monkeypatch):
    seen = {}

    def fake_llm(data, label, **kwargs):
        seen.update(kwargs)
        return _model_reply(
            ("Do goals add to value?", "previous_value", [], "xgboost", ["previous_value", "goals"]),
            ("Does Random Forest use minutes well?", "median", [], "random_forest", ["minutes_played", "age_at_season_start"]),
            ("Do assists add to value?", "previous_value", [], "xgboost", ["previous_value", "assists"]))

    monkeypatch.setattr(assistant, "_llm", fake_llm)
    body = TestClient(app).post("/assistant/hypotheses", json={"data": {"count": 3}}).json()

    assert body["source"] == "ollama" and body["from_model"] == 3
    assert [h["question"] for h in body["hypotheses"]][0] == "Do goals add to value?"
    schema = seen["schema"]["properties"]["hypotheses"]["items"]["properties"]
    assert "xgboost" in schema["challenger_model"]["enum"] and "goals" in schema["challenger_features"]["items"]["enum"]
    assert "Measurements:" not in seen["prompt"] and "already tested" in seen["prompt"].lower()


def test_an_echoed_or_invalid_reply_is_reported_as_template(monkeypatch):
    monkeypatch.setattr(assistant, "_llm", lambda data, label, **kwargs: json.dumps({"request": {"count": 3}}))

    body = TestClient(app).post("/assistant/hypotheses", json={"data": {"count": 3}}).json()

    assert body["source"] == "template" and body["from_model"] == 0
    assert len(body["hypotheses"]) == 3


def test_the_schema_is_sent_to_ollama_as_the_format(monkeypatch):
    sent = {}

    class Reply:
        def raise_for_status(self):
            pass

        def json(self):
            return {"message": {"content": "{}"}}

    def fake_post(url, json, timeout):
        sent.update(json)
        return Reply()

    monkeypatch.setattr(assistant.httpx, "post", fake_post)
    assistant._llm({}, "label", prompt="Do the task.", schema={"type": "object"})

    assert sent["format"] == {"type": "object"}
    assert sent["messages"][0]["content"] == "Do the task."
