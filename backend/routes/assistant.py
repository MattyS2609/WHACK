"""Constrained assistant text endpoints backed by a local Ollama model."""

import os
import json
import re
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from research import config as research_config

router = APIRouter(prefix="/assistant", tags=["assistant"])


class Payload(BaseModel):
    data: dict[str, Any]


def _llm(data: dict[str, Any], label: str, *, json_response: bool = False) -> str:
    prompt = (
        f"Write a concise {label.lower()}. Use only the supplied JSON measurements. "
        "Separate measured numbers from opinions and do not invent statistics.\n"
        f"Measurements: {data}"
    )
    if json_response:
        prompt += (
            "\nReturn only one JSON object with exactly these fields: "
            'question (string), model (string), and features (array of strings). '
            "Do not use markdown or explanatory text."
        )
    try:
        request = {
            "model": os.environ.get("OLLAMA_MODEL", "llama3.2:3b"),
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "options": {"temperature": 0.2},
        }
        if json_response:
            request["format"] = "json"
        response = httpx.post(
            os.environ.get("OLLAMA_API_URL", "http://localhost:11434") + "/api/chat",
            json=request,
            timeout=float(os.environ.get("OLLAMA_TIMEOUT_SECONDS", "120")),
        )
        response.raise_for_status()
        content = response.json()["message"]["content"]
    except httpx.ConnectError as error:
        raise HTTPException(status_code=503, detail="Ollama is not running or the configured model is unavailable") from error
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
        raise HTTPException(status_code=502, detail="Ollama returned an invalid response") from error
    return str(content)


@router.post("/summary")
def summary(payload: Payload) -> dict[str, str]:
    return {"text": _llm(payload.data, "Evidence summary")}


@router.post("/scouting-report")
def scouting_report(payload: Payload) -> dict[str, str]:
    return {"text": _llm(payload.data, "Scouting report")}


def _allowed() -> dict[str, list[str]]:
    return {
        "models": sorted(research_config.MODELS),
        "features": sorted(set(research_config.ALLOWED_FEATURES) | set(research_config.FEATURE_ALIASES)),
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
    proposal = _parse_json(_llm({
        "request": config,
        "allowed_models": allowed["models"],
        "allowed_features": allowed["features"],
    }, "research hypothesis as JSON", json_response=True))
    requested_model = config.get("model")
    requested_features = config.get("features")
    if (
        proposal.get("model") == "previous_value"
        and proposal.get("features", ["previous_value"]) == ["previous_value"]
        and requested_model in allowed["models"]
        and isinstance(requested_features, list)
        and requested_features
    ):
        proposal["model"] = requested_model
        proposal["features"] = requested_features
    model = proposal.get("model", "previous_value")
    features = proposal.get("features", ["previous_value"])
    if model not in allowed["models"] or not isinstance(features, list) or not set(features).issubset(allowed["features"]):
        raise HTTPException(status_code=422, detail="Hypothesis uses a model or feature outside the allowed research set")
    if model == "previous_value" and features == ["previous_value"]:
        raise HTTPException(status_code=422, detail="The assistant proposed no change from the baseline")
    return {"hypotheses": [{
        "id": "assistant-1",
        "question": str(proposal.get("question", "Does this configuration improve MAE?")),
        "baseline": {"model": "previous_value", "features": ["previous_value"]},
        "challenger": {"model": model, "features": features},
        "submitted_by": "assistant",
    }]}
