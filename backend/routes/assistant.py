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


def _llm(data: dict[str, Any], label: str, *, json_response: bool = False,
         prompt: str | None = None, schema: dict | None = None) -> str:
    """Ask Ollama. `prompt` replaces the default write-up instruction; `schema` constrains a JSON reply
    (Ollama structured outputs), so a small model cannot return names outside the schema's enums."""
    if prompt is None:
        prompt = (
            f"Write a concise {label.lower()}. Use only the supplied JSON measurements. "
            "Separate measured numbers from opinions and do not invent statistics.\n"
            f"Measurements: {data}"
        )
    if json_response and schema is None:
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
        if schema is not None:
            request["format"] = schema
        elif json_response:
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
        counts = {v: sum(r.get("verdict") == v for r in results) for v in ("real", "lucky", "rejected", "inconclusive")}
        measured = [f"{len(results)} hypotheses tested: {counts['real']} real, {counts['lucky']} lucky, "
                    f"{counts['rejected']} rejected, {counts['inconclusive']} inconclusive."]
        measured += [f"{r.get('id', '?')} ({r.get('verdict', '?')}): {r.get('explanation', '')}" for r in results]
        opinion = ("Act on the real results; treat lucky or inconclusive ones as ideas that need more "
                   "seasons of evidence.")
    elif "verdict" in data and "explanation" in data:
        measured = [f"{data.get('id', 'Result')}: {data.get('question', '')}".strip(),
                    f"Verdict: {data['verdict']}.", str(data["explanation"])]
        opinion = ("Treat 'real' and 'rejected' verdicts as evidence worth acting on, and 'lucky' or "
                   "'inconclusive' ones as a reason to gather more seasons before relying on them.")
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
    ("Can age and minutes played alone beat a basic median heuristic?", "median", [], "xgboost",
     ["age_at_season_start", "minutes_played"]),
    ("Can last season's minutes, goals and assists beat a basic median heuristic?", "median", [], "random_forest",
     ["previous_season_minutes_played", "previous_season_goals", "previous_season_assists"]),
    ("Can league and age alone beat a basic median heuristic?", "median", [], "xgboost",
     ["historical_domestic_competition_id", "age_at_season_start"]),
    ("Can season-on-season performance trends beat a basic median heuristic?", "median", [], "xgboost",
     ["minutes_change", "goals_change", "assists_change", "age_at_season_start"]),
]
PREVIOUS_VALUE_NAMES = {"previous_value", "previous_market_value_in_eur"}
HEURISTIC = "median"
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


def _tested_ids() -> set[str]:
    from research.report import load_report

    report = load_report() or {}
    return {r["id"] for r in report.get("results", [])}


FEATURE_MEANINGS = {
    "previous_value": "the player's last recorded market value (same as previous_market_value_in_eur)",
    "previous_market_value_in_eur": "the player's last recorded market value",
    "previous_valuation_age_days": "how many days old that last valuation is",
    "age_at_season_start": "age at the start of the season",
    "minutes_played": "minutes played this season", "goals": "goals this season", "assists": "assists this season",
    "previous_season_minutes_played": "minutes played last season", "previous_season_goals": "goals last season",
    "previous_season_assists": "assists last season",
    "minutes_change": "change in minutes since last season", "goals_change": "change in goals since last season",
    "assists_change": "change in assists since last season",
    "historical_domestic_competition_id": "the domestic league played in that season",
}
MODEL_MEANINGS = {
    "median": "a heuristic that always predicts the typical value (no features)",
    "previous_value": "a heuristic that predicts the last recorded value unchanged (no features)",
    "xgboost": "gradient-boosted trees (needs features)", "random_forest": "a random forest (needs features)",
}


def _tested_configs() -> list[str]:
    """Readable baseline -> challenger lines for every hypothesis already in the report."""
    from research.report import load_report

    lines = []
    for result in (load_report() or {}).get("results", []):
        baseline, challenger = result.get("baseline"), result.get("challenger")
        if isinstance(baseline, dict) and isinstance(challenger, dict):
            lines.append(f"{baseline['model']} -> {challenger['model']} with {', '.join(challenger.get('features') or []) or 'no features'}")
    return lines


def _split(count: int) -> tuple[int, int]:
    """(against previous valuation, against the basic heuristic): the larger half to the previous valuation."""
    previous = (count + 1) // 2
    return previous, count - previous


def _hypothesis_prompt(count: int, allowed: dict[str, list[str]], request: dict[str, Any]) -> str:
    previous, heuristic = _split(count)
    models = "\n".join(f"- {name}: {MODEL_MEANINGS.get(name, name)}" for name in ("xgboost", "random_forest")
                       if name in allowed["models"])
    features = "\n".join(f"- {name}: {FEATURE_MEANINGS.get(name, name.replace('_', ' '))}" for name in allowed["features"])
    tested = "\n".join(f"- {line}" for line in _tested_configs()) or "- (none yet)"
    focus = f"\nThe user asked: {request['question']}" if request.get("question") else ""
    return (
        "You are a football valuation researcher. Propose new, testable hypotheses about predicting a "
        "player's next market value. Each hypothesis gives a learning model (the challenger) a feature set "
        f"that might beat a baseline.{focus}\n\n"
        f"Return two groups. Every hypothesis must differ from the others and from the already tested ones below.\n"
        f"1. against_previous_value: exactly {previous}. The baseline predicts the player's last recorded value "
        "unchanged. The challenger uses previous_value plus the feature(s) being tested, so the test asks whether "
        "they add information to the last valuation.\n"
        f"2. against_heuristic: exactly {heuristic}. The baseline is a basic heuristic that always predicts the "
        "typical (median) value. The challenger must NOT use the previous value; it tests whether statistics "
        "alone (performance, age, minutes, trends or league) carry information about value.\n\n"
        f"Challenger models:\n{models}\n\nFeatures:\n{features}\n\n"
        f"Already tested (baseline -> challenger):\n{tested}\n\n"
        "Example: {\"against_previous_value\": [{\"question\": \"Does last season's goal tally add to the "
        "previous value?\", \"challenger_model\": \"xgboost\", \"challenger_features\": [\"previous_value\", "
        "\"previous_season_goals\"]}], \"against_heuristic\": [{\"question\": \"Can minutes and age alone beat "
        "a basic median heuristic?\", \"challenger_model\": \"random_forest\", \"challenger_features\": "
        "[\"minutes_played\", \"age_at_season_start\"]}]}\n\n"
        "Write each question as one plain-English sentence."
    )


def _hypothesis_schema(count: int, allowed: dict[str, list[str]]) -> dict:
    """JSON schema for Ollama: two groups of fixed size; models and features only from the allowed names.

    Heuristic-group challengers cannot use the previous value at all.
    """
    previous, heuristic = _split(count)
    learners = [m for m in allowed["models"] if m in ("xgboost", "random_forest")]

    def group(size: int, features: list[str]) -> dict:
        item = {"type": "object", "properties": {
            "question": {"type": "string"},
            "challenger_model": {"type": "string", "enum": learners},
            "challenger_features": {"type": "array", "items": {"type": "string", "enum": features}, "minItems": 1},
        }, "required": ["question", "challenger_model", "challenger_features"]}
        return {"type": "array", "items": item, "minItems": size, "maxItems": size}

    statistics_only = [f for f in allowed["features"] if f not in PREVIOUS_VALUE_NAMES]
    return {"type": "object", "properties": {
        "against_previous_value": group(previous, allowed["features"]),
        "against_heuristic": group(heuristic, statistics_only),
    }, "required": ["against_previous_value", "against_heuristic"]}


def _from_group(item: dict, baseline: str) -> dict | None:
    """A proposal from one group item, with the group's fixed baseline."""
    if not isinstance(item, dict) or not isinstance(item.get("challenger_features"), list):
        return None
    features = [str(f) for f in item["challenger_features"]]
    if baseline == "previous_value" and not PREVIOUS_VALUE_NAMES & set(features):
        features = ["previous_value", *features]  # the test is whether the feature adds to the previous value
    if baseline == HEURISTIC and PREVIOUS_VALUE_NAMES & set(features):
        return None
    return _proposal(item.get("question"), baseline, [], item.get("challenger_model"), features)


@router.post("/hypotheses")
def hypotheses(payload: Payload) -> dict[str, Any]:
    """Propose `count` (default 3, at most 6) distinct, valid hypotheses not already in the report.

    A batch mixes two baselines: the larger half against the previous valuation (does a
    feature add to it?) and the rest against the basic median heuristic (do statistics
    alone carry value information?). Ollama proposes first; anything invalid, identical to its baseline, repeated or
    already tested is dropped, and the shortfall is filled with the requested
    configuration and then the offline pool. `source` is "ollama" only when at least one
    of Ollama's own proposals is used; `from_model` counts them.
    """
    config = payload.data
    count = config.get("count", DEFAULT_COUNT)
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= MAX_COUNT:
        raise HTTPException(status_code=422, detail=f"count must be between 1 and {MAX_COUNT}")
    allowed = _allowed()
    tested = _tested_ids()
    try:
        reply = _parse_json(_llm(config, "research hypotheses as JSON", json_response=True,
                                 prompt=_hypothesis_prompt(count, allowed, config),
                                 schema=_hypothesis_schema(count, allowed)))
        groups = {name: reply.get(name) if isinstance(reply.get(name), list) else []
                  for name in ("against_previous_value", "against_heuristic")}
        suggested = ([_from_group(item, "previous_value") for item in groups["against_previous_value"]]
                     + [_from_group(item, HEURISTIC) for item in groups["against_heuristic"]])
    except LLMUnavailable:
        suggested = []
    requested = _proposal(config.get("question"), "previous_value", [], config.get("model"), config.get("features")) \
        if config.get("model") else None
    pool = [_proposal(*item) for item in OFFLINE_POOL]
    model_ids = {c["id"] for c in suggested if c}

    # Fill each baseline group in order (Ollama first, then the requested configuration, then the
    # offline pool); if one group runs short, the other makes up the count.
    candidates = [c for c in [*suggested, requested, *pool] if c is not None and c["id"] not in tested]
    by_group = {"previous_value": [c for c in candidates if c["baseline"]["model"] == "previous_value"],
                HEURISTIC: [c for c in candidates if c["baseline"]["model"] == HEURISTIC]}
    chosen, seen = [], set()

    def take(group: list[dict], limit: int) -> None:
        for candidate in group:
            if len(chosen) >= limit:
                return
            key = json.dumps([candidate["baseline"], candidate["challenger"]], sort_keys=True)
            if candidate["id"] in seen or key in seen:
                continue
            seen.update({candidate["id"], key})
            chosen.append(candidate)

    previous, heuristic = _split(count)
    take(by_group["previous_value"], previous)
    take(by_group[HEURISTIC], previous + heuristic)
    take(by_group["previous_value"] + by_group[HEURISTIC] + candidates, count)
    from_model = sum(c["id"] in model_ids for c in chosen)
    if not chosen:
        raise HTTPException(status_code=422, detail="Every candidate hypothesis has already been tested")
    return {"source": "ollama" if from_model else "template", "from_model": from_model, "hypotheses": chosen}
