"""Research endpoints (Developer 2): hypotheses, experiments, the report, and running new hypotheses.

Results come from `python -m research.run`. POST /research/run tests one submitted
hypothesis (validated against the allowed models and features) and re-judges the
whole report, since the Holm correction spans every hypothesis.
"""

import json
from functools import lru_cache
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException

from research import config
from research.data import load_research_data
from research.hypotheses import BUILTIN_HYPOTHESES, normalize_hypothesis
from research.report import load_report
from research.run import (reset_submitted_hypotheses, run_batch, run_combination,
                          run_submitted, submitted_hypotheses)

router = APIRouter(prefix="/research", tags=["research"])


@router.get("/allowed")
def allowed() -> dict[str, Any]:
    """Expose the same constraints used to validate submitted experiments."""
    return {
        "models": list(config.MODELS),
        "features": config.ALLOWED_FEATURES,
        "feature_aliases": config.FEATURE_ALIASES,
        "hyperparameters": {
            model: {
                name: {"type": {int: "integer", float: "number", bool: "boolean"}[kind],
                       "minimum": lower, "maximum": upper}
                for name, (kind, lower, upper) in parameters.items()
            } for model, parameters in config.MODELS.items()
        },
        "default_hyperparameters": config.DEFAULT_HYPERPARAMETERS,
        "test_seasons": config.WALK_FORWARD_SEASONS,
        "min_test_seasons": config.MIN_TEST_SEASONS,
        "final_season": config.FINAL_SEASON,
    }


@lru_cache(maxsize=1)
def _load_once() -> pd.DataFrame:
    return load_research_data()


def get_research_data() -> pd.DataFrame:
    """Valuation snapshots, loaded on first use. Restart the server after regenerating data."""
    try:
        return _load_once()
    except (OSError, ValueError) as error:
        raise HTTPException(status_code=503, detail=f"Research data unavailable: {error}") from error


@router.get("/hypotheses")
def hypotheses() -> list[dict[str, Any]]:
    """Built-in hypotheses H1-H5 followed by submitted ones, with configs and defaults filled in."""
    return [normalize_hypothesis(h) for h in BUILTIN_HYPOTHESES] + submitted_hypotheses()


@router.get("/experiments")
def experiments() -> list[dict[str, Any]]:
    """Every saved experiment: config, walk-forward and final-season results, breakdowns, importance."""
    if not config.EXPERIMENTS_DIR.is_dir():
        return []
    return [json.loads(path.read_text()) for path in sorted(config.EXPERIMENTS_DIR.glob("exp-*.json"))]


@router.get("/report")
def report() -> dict[str, Any]:
    """The latest research report; verdicts are under `results`."""
    latest = load_report()
    if latest is None:
        raise HTTPException(status_code=404, detail="No research report yet; run `python -m research.run`")
    return latest


@router.post("/run")
def run(hypothesis: dict[str, Any], data: pd.DataFrame = Depends(get_research_data)) -> dict[str, Any]:
    """Test one hypothesis and add it to the report. 422 if it uses anything outside the allowed set."""
    try:
        normalize_hypothesis(hypothesis, hypothesis.get("submitted_by", "api"))
        return run_submitted(hypothesis, data=data)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/run-batch")
def run_many(body: dict[str, Any], data: pd.DataFrame = Depends(get_research_data)) -> dict[str, Any]:
    """Test several hypotheses together (`{"hypotheses": [...]}`, at most 6) under one Holm correction.

    One invalid hypothesis rejects the whole batch with 422 before anything runs.
    """
    hypotheses = body.get("hypotheses")
    if not isinstance(hypotheses, list):
        raise HTTPException(status_code=422, detail="Body must be {\"hypotheses\": [...]}")
    try:
        return {"results": run_batch(hypotheses, data=data)}
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/reset")
def reset(data: pd.DataFrame = Depends(get_research_data)) -> dict[str, Any]:
    """Archive submitted hypotheses and reset the active report to built-ins."""
    try:
        result = reset_submitted_hypotheses(data=data)
        return {"archived_count": result["archived_count"], "history_path": result["history_path"],
                "report": result["report"]}
    except (OSError, ValueError) as error:
        raise HTTPException(status_code=500, detail=f"Could not reset hypotheses: {error}") from error


@router.post("/combine")
def combine(data: pd.DataFrame = Depends(get_research_data)) -> dict[str, Any]:
    """Merge the best 'real' hypotheses into one candidate and test it against the strongest parent.

    Returns `{"parents", "reason", "result", "beats_best_parent"}`; `result` is null
    (with the reason) when no worthwhile combination exists.
    """
    try:
        return run_combination(data=data)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
