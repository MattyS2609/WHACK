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
            "\nReturn only one JSON object with one field, hypotheses: an array of as many distinct "
            "hypotheses as the request's count. Each has exactly these fields: "
            'question (string), baseline_model (string), baseline_features (array of strings), '
            'challenger_model (string), and challenger_features (array of strings). '
            "Choose a meaningful baseline heuristic from the supplied baseline options. "
            "Do not default to previous_value unless it is the most appropriate comparison. "
            "Each challenger must test a different, plausible idea, and must not repeat the already_tested list. "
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
    if isinstance(data.get("results"), list) and data["results"]:
        results = [r for r in data["results"] if isinstance(r, dict)]
        counts = {v: sum(r.get("verdict") == v for r in results) for v in ("real", "lucky", "inconclusive")}
        measured = [f"{len(results)} hypotheses tested: {counts['real']} real, {counts['lucky']} lucky, "
                    f"{counts['inconclusive']} inconclusive."]
        measured += [f"{r.get('id', '?')} ({r.get('verdict', '?')}): {r.get('explanation', '')}" for r in results]
        opinion = ("Act on the real results; treat lucky or inconclusive ones as ideas that need more "
                   "seasons of evidence.")
    elif "verdict" in data and "explanation" in data:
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


# Offline proposals: meaningful questions, tried in order, skipping any already tested.
OFFLINE_POOL = [
    ("Does age add to the previous valuation?", "previous_value", [], "xgboost",
     ["previous_value", "age_at_season_start"]),
    ("Do current-season minutes, goals and assists add to the previous valuation?", "previous_value", [], "xgboost",
     ["previous_value", "minutes_played", "goals", "assists"]),
    ("Do season-on-season performance trends add to the previous valuation?", "previous_value", [], "xgboost",
     ["previous_value", "minutes_change", "goals_change", "assists_change"]),
    ("Does how old the last valuation is change its usefulness?", "previous_value", [], "xgboost",
     ["previous_value", "previous_valuation_age_days"]),
    ("Does the league a player plays in add to the previous valuation?", "previous_value", [], "xgboost",
     ["previous_value", "historical_domestic_competition_id"]),
    ("Do performance statistics alone beat the median heuristic?", "median", [], "xgboost",
     ["age_at_season_start", "minutes_played", "goals", "assists"]),
    ("Does Random Forest make better use of age and minutes than the previous valuation alone?", "previous_value", [],
     "random_forest", ["previous_value", "age_at_season_start", "minutes_played"]),
]
DEFAULT_COUNT, MAX_COUNT = 3, research_config.MAX_BATCH


def _proposal(question, baseline_model, baseline_features, challenger_model, challenger_features) -> dict | None:
    """A validated hypothesis, or None if it breaks the research engine's rules or changes nothing."""
    from research.hypotheses import normalize_hypothesis

    if not isinstance(challenger_features, list) or not isinstance(baseline_features or [], list):
        return None
    hypothesis = {
        "id": _hypothesis_id(str(baseline_model), str(challenger_model), [str(f) for f in challenger_features]),
        "question": str(question or "Does this configuration improve MAE?"),
        "baseline": {"model": baseline_model, "features": list(baseline_features or [])},
        "challenger": {"model": challenger_model, "features": list(challenger_features)},
        "submitted_by": "assistant",
    }
    try:
        normalize_hypothesis(hypothesis, "assistant")
    except ValueError:
        return None
    return hypothesis


def _from_model(item: dict) -> dict | None:
    if not isinstance(item, dict):
        return None
    baseline_model = item.get("baseline_model") or "median"
    return _proposal(item.get("question"), baseline_model, item.get("baseline_features") or [],
                     item.get("challenger_model", item.get("model")), item.get("challenger_features", item.get("features")))


def _tested_ids() -> set[str]:
    from research.report import load_report

    report = load_report() or {}
    return {r["id"] for r in report.get("results", [])}


@router.post("/hypotheses")
def hypotheses(payload: Payload) -> dict[str, Any]:
    """Propose `count` (default 3, at most 6) distinct, valid hypotheses not already in the report.

    Ollama proposes first; anything invalid, identical to its baseline, repeated or
    already tested is dropped, and the shortfall is filled with the requested
    configuration and then the offline pool. `source` says whether Ollama contributed.
    """
    config = payload.data
    count = config.get("count", DEFAULT_COUNT)
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= MAX_COUNT:
        raise HTTPException(status_code=422, detail=f"count must be between 1 and {MAX_COUNT}")
    allowed = _allowed()
    tested = _tested_ids()
    try:
        reply = _parse_json(_llm({
            "request": config, "count": count, "already_tested": sorted(tested),
            "allowed_models": allowed["models"], "allowed_features": allowed["features"],
        }, "research hypotheses as JSON", json_response=True))
        suggested = [_from_model(item) for item in (reply.get("hypotheses") or [reply])]
        source = "ollama"
    except LLMUnavailable:
        suggested, source = [], "template"
    requested = _proposal(config.get("question"), "previous_value", [], config.get("model"), config.get("features")) \
        if config.get("model") else None
    pool = [_proposal(*item) for item in OFFLINE_POOL]

    chosen, seen = [], set()
    for candidate in [*suggested, requested, *pool]:
        if candidate is None or candidate["id"] in seen or candidate["id"] in tested:
            continue
        key = json.dumps([candidate["baseline"], candidate["challenger"]], sort_keys=True)
        if key in seen:
            continue
        seen.update({candidate["id"], key})
        chosen.append(candidate)
        if len(chosen) == count:
            break
    if not chosen:
        raise HTTPException(status_code=422, detail="Every candidate hypothesis has already been tested")
    return {"source": source, "hypotheses": chosen}
