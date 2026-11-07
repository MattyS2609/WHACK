"""Constrained assistant text endpoints.

The assistant receives measurements as JSON and is not allowed to create new
statistics. Set ASSISTANT_MOCK_MODE=true for offline demo text.
"""

import os
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/assistant", tags=["assistant"])


class Payload(BaseModel):
    data: dict[str, Any]


def _text(data: dict[str, Any], label: str) -> str:
    measurements = ", ".join(f"{key}: {value}" for key, value in data.items() if isinstance(value, (int, float, str)))
    return f"{label}\n\nMeasurements: {measurements or 'No numeric measurements supplied.'}\n\nOpinion: use this evidence as a starting point and validate role fit with live scouting."


def _llm(data: dict[str, Any], label: str) -> str:
    if os.environ.get("ASSISTANT_MOCK_MODE", "true").lower() == "true":
        return _text(data, label)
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
            headers={"Authorization": f"Bearer {key}"},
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
    return {"text": _llm(payload.data, "Evidence summary")}


@router.post("/scouting-report")
def scouting_report(payload: Payload) -> dict[str, str]:
    return {"text": _llm(payload.data, "Scouting report")}


@router.post("/hypotheses")
def hypotheses(payload: Payload) -> dict[str, Any]:
    allowed_models = {"xgboost", "random_forest", "previous_value"}
    allowed_features = {"age_at_season_start", "minutes_played", "goals", "assists", "previous_value"}
    config = payload.data
    model = config.get("model", "previous_value")
    features = config.get("features", ["previous_value"])
    if model not in allowed_models or not isinstance(features, list) or not set(features).issubset(allowed_features):
        raise HTTPException(status_code=422, detail="Hypothesis uses a model or feature outside the allowed research set")
    return {"hypotheses": [{"id": "assistant-1", "question": str(config.get("question", "Does this configuration improve MAE?")), "baseline": {"model": "previous_value", "features": ["previous_value"]}, "challenger": {"model": model, "features": features}, "submitted_by": "assistant"}]}
