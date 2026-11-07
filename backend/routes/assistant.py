"""Constrained assistant endpoints backed by a local Ollama model.

When Ollama is not reachable, every endpoint still answers from a deterministic
template built only from the supplied numbers, labelled `source: "template"`, so
the demo never depends on a running language model.
"""

import hashlib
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


class LLMUnavailable(Exception):
    """Ollama is not running, or the configured model is not installed."""


def _llm(data: dict[str, Any], label: str, *, json_response: bool = False) -> str:
    prompt = (
        f"Write a concise {label.lower()}. Use only the supplied JSON measurements. "
        "Separate measured numbers from opinions and do not invent statistics.\n"
        f"Measurements: {data}"
    )
    if json_response:
        prompt += (
            "\nReturn only one JSON object with exactly these fields: "
            'question (string), baseline_model (string), baseline_features (array of strings), '
            'challenger_model (string), and challenger_features (array of strings). '
            "Choose a meaningful baseline heuristic from the supplied baseline options. "
            "Do not default to previous_value unless it is the most appropriate comparison. "
            "Choose a challenger that tests a distinct, plausible idea. Do not use markdown or explanatory text."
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
    except (httpx.ConnectError, httpx.ConnectTimeout) as error:
        raise LLMUnavailable("Ollama is not running") from error
    except httpx.HTTPStatusError as error:
        if error.response.status_code == 404:
            raise LLMUnavailable("The configured Ollama model is not installed") from error
        raise HTTPException(status_code=502, detail="Ollama returned an invalid response") from error
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
        raise HTTPException(status_code=502, detail="Ollama returned an invalid response") from error
    return str(content)


def _money(value: Any) -> str:
    number = float(value)
    return f"€{number / 1e6:.1f}m" if abs(number) >= 1e6 else f"€{number / 1e3:.0f}k"


def _template(data: dict[str, Any], label: str) -> str:
    """Offline text that restates only supplied numbers; opinions are generic and number-free."""
    if "verdict" in data and "explanation" in data:
        measured = [f"{data.get('id', 'Result')}: {data.get('question', '')}".strip(),
                    f"Verdict: {data['verdict']}.", str(data["explanation"])]
        opinion = ("Treat a 'real' verdict as evidence worth acting on, and a 'lucky' or 'inconclusive' "
                   "one as a reason to gather more seasons before relying on it.")
    elif isinstance(data.get("player"), dict):
        player, stats = data["player"], data["player"].get("stats") or {}
        value = player.get("predictedValue", player.get("predicted_value"))
        facts = [f"{player.get('name', 'This player')}, {player.get('position', 'unknown position')}, "
                 f"age {player.get('age', 'unknown')}."]
        played = [f"{stats[k]:,.0f} {k.replace('_played', '')}" for k in ("minutes_played", "goals", "assists")
                  if isinstance(stats.get(k), (int, float))]
        if played:
            facts.append("Latest season: " + ", ".join(played) + ".")
        if isinstance(value, (int, float)):
            facts.append(f"Predicted value: {_money(value)}.")
        measured = facts + ([f"Requested by {data['club']}."] if data.get("club") else [])
        opinion = "Use these measurements as a starting point and confirm role fit with live scouting."
    else:
        measured = [f"{key.replace('_', ' ')}: {value}" for key, value in data.items()
                    if isinstance(value, (int, float, str)) and not isinstance(value, bool)] or ["No measurements supplied."]
        opinion = "No language model is available, so no interpretation is added."
    return (f"{label} (offline template; no language model was used)\n\nMeasured: " + " ".join(measured)
            + f"\n\nOpinion: {opinion}")


def _text(data: dict[str, Any], label: str) -> dict[str, str]:
    try:
        return {"text": _llm(data, label), "source": "ollama"}
    except LLMUnavailable:
        return {"text": _template(data, label), "source": "template"}


@router.post("/summary")
def summary(payload: Payload) -> dict[str, str]:
    """Evidence summary of a research result; `source` says whether Ollama or the template wrote it."""
    return _text(payload.data, "Evidence summary")


@router.post("/scouting-report")
def scouting_report(payload: Payload) -> dict[str, str]:
    """Scouting report from `{"player": ..., "club": ...}`, separating measurements from opinion."""
    return _text(payload.data, "Scouting report")


def _hypothesis_id(baseline_model: str, model: str, features: list[str]) -> str:
    """Stable per configuration, so new configurations add to the report instead of replacing one."""
    digest = hashlib.sha1(f"{baseline_model}|{model}|{','.join(sorted(features))}".encode()).hexdigest()[:6]
    return f"assistant-{model[:20]}-{digest}"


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
    try:
        proposal = _parse_json(_llm({
            "request": config,
            "allowed_models": allowed["models"],
            "allowed_features": allowed["features"],
        }, "research hypothesis as JSON", json_response=True))
        source = "ollama"
    except LLMUnavailable:
        # Offline: test the configuration the user asked about, validated below like any proposal.
        proposal = {"question": config.get("question"), "baseline_model": "previous_value",
                    "baseline_features": ["previous_value"], "challenger_model": config.get("model") or "xgboost",
                    "challenger_features": config.get("features") or ["previous_value", "age_at_season_start"]}
        source = "template"
    baseline_model = proposal.get("baseline_model")
    baseline_features = proposal.get("baseline_features")
    if baseline_model is None:
        baseline_model = "median" if source == "ollama" else "previous_value"
        baseline_features = []
    baseline_features = baseline_features or []
    challenger_model = proposal.get("challenger_model", proposal.get("model", "xgboost"))
    challenger_features = proposal.get("challenger_features", proposal.get("features", ["previous_value", "age_at_season_start"]))
    if baseline_model not in allowed["models"] or not isinstance(baseline_features, list) or not set(baseline_features).issubset(allowed["features"]):
        raise HTTPException(status_code=422, detail="Hypothesis uses a model or feature outside the allowed research set")
    if challenger_model not in allowed["models"] or not isinstance(challenger_features, list) or not set(challenger_features).issubset(allowed["features"]):
        raise HTTPException(status_code=422, detail="Hypothesis uses a model or feature outside the allowed research set")
    hypothesis = {
        "id": _hypothesis_id(baseline_model, challenger_model, challenger_features),
        "question": str(proposal.get("question") or "Does this configuration improve MAE?"),
        "baseline": {"model": baseline_model, "features": baseline_features},
        "challenger": {"model": challenger_model, "features": challenger_features},
        "submitted_by": "assistant",
    }
    if baseline_model == challenger_model and baseline_features == challenger_features:
        raise HTTPException(status_code=422, detail="The assistant proposed no change from the baseline")
    return {"source": source, "hypotheses": [hypothesis]}
