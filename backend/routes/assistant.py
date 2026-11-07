"""Constrained assistant text endpoints backed by the configured LLM provider."""

import os
import json
import re
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/assistant", tags=["assistant"])


class Payload(BaseModel):
    data: dict[str, Any]


def _mock_mode() -> bool:
    return os.environ.get("ASSISTANT_MOCK_MODE", "true").strip().lower() == "true"


def _llm(data: dict[str, Any], label: str) -> str:
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise HTTPException(status_code=503, detail="OPENAI_API_KEY is not configured")
    prompt = (
        f"Write a concise {label.lower()}. Use only the supplied JSON measurements. "
        "Separate measured numbers from opinions and do not invent statistics.\n"
        f"Measurements: {data}"
    )
    try:
        response = httpx.post(
            os.environ.get("OPENAI_API_URL", "https://api.openai.com/v1/chat/completions"),
            headers={"Authorization": "Bearer " + key},
            json={"model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"), "messages": [{"role": "user", "content": prompt}], "temperature": 0.2},
            timeout=30,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
        raise HTTPException(status_code=502, detail="The assistant provider returned an invalid response") from error
    return str(content)


@router.post("/summary")
def summary(payload: Payload) -> dict[str, str]:
    if _mock_mode():
        return {"text": "Summary generated from the supplied research measurements."}
    return {"text": _llm(payload.data, "Evidence summary")}


@router.post("/scouting-report")
def scouting_report(payload: Payload) -> dict[str, str]:
    if _mock_mode():
        return {"text": "Scouting report generated from the supplied player measurements."}
    return {"text": _llm(payload.data, "Scouting report")}


def _allowed() -> dict[str, list[str]]:
    return {
        "models": ["median", "previous_value", "random_forest", "xgboost"],
        "features": ["age_at_season_start", "minutes_played", "goals", "assists", "previous_value"],
    }


def _parse_json(text: str) -> dict[str, Any]:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise HTTPException(status_code=502, detail="The assistant returned no hypothesis configuration")
    try:
        value = json.loads(match.group(0))
    except json.JSONDecodeError as error:
        raise HTTPException(status_code=502, detail="The assistant returned invalid hypothesis JSON") from error
    if not isinstance(value, dict):
        raise HTTPException(status_code=502, detail="The assistant returned an invalid hypothesis configuration")
    return value


@router.post("/hypotheses")
def hypotheses(payload: Payload) -> dict[str, Any]:
    config = payload.data
    allowed = _allowed()
    if _mock_mode():
        proposal = config
    else:
        proposal = _parse_json(_llm({
            "request": config,
            "allowed_models": allowed["models"],
            "allowed_features": allowed["features"],
        }, "research hypothesis as JSON"))
    model = proposal.get("model", "previous_value")
    features = proposal.get("features", ["previous_value"])
    if model not in allowed["models"] or not isinstance(features, list) or not set(features).issubset(allowed["features"]):
        raise HTTPException(status_code=422, detail="Hypothesis uses a model or feature outside the allowed research set")
    return {"hypotheses": [{
        "id": "assistant-1",
        "question": str(proposal.get("question", "Does this configuration improve MAE?")),
        "baseline": {"model": "previous_value", "features": ["previous_value"]},
        "challenger": {"model": model, "features": features},
        "submitted_by": "assistant",
    }]}
