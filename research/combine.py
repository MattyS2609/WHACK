"""Combine the best "real" hypotheses into one stronger candidate, to be tested like any other.

Parents are results with a "real" verdict where the challenger (a learning model)
beat its baseline; the best parent has the lowest walk-forward MAE. The candidate
keeps the best parent's model and settings and
uses the union of the parents' features. It is tested against the best parent's
own challenger, so a "real" verdict means the combination beats the strongest
idea it came from, not just a simple heuristic. The test joins the usual Holm
correction, so combining cannot manufacture a discovery.
"""

from __future__ import annotations

import hashlib
import json

LEARNING_MODELS = {"xgboost", "random_forest"}
MAX_PARENTS = 3


def propose_combination(results: list[dict]) -> dict:
    """Return `{"hypothesis": dict | None, "parents": [ids], "reason": str}`."""
    # Every hypothesis uses the same test seasons, so challenger MAEs are directly comparable;
    # improvements are not (each is measured against a different baseline).
    parents = sorted((r for r in results if _qualifies(r)), key=lambda r: r["challenger_mae"])[:MAX_PARENTS]
    ids = [r["id"] for r in parents]
    if len(parents) < 2:
        return {"hypothesis": None, "parents": ids,
                "reason": f"Combining needs at least two 'real' hypotheses where a learning model beat its "
                          f"baseline; found {len(parents)}."}
    best = parents[0]
    features = list(dict.fromkeys(f for parent in parents for f in parent["challenger"]["features"]))
    if set(features) == set(best["challenger"]["features"]):
        return {"hypothesis": None, "parents": ids,
                "reason": f"{best['id']}, the most accurate parent, already uses every feature of "
                          f"{', '.join(ids[1:])}, so combining them adds no new features."}
    baseline = best["challenger"]
    challenger = {**best["challenger"], "features": features}
    for result in results:
        if _same(result.get("baseline"), baseline) and _same(result.get("challenger"), challenger):
            return {"hypothesis": None, "parents": ids,
                    "reason": f"This combination was already tested as {result['id']}."}
    digest = hashlib.sha1(json.dumps([baseline, challenger], sort_keys=True).encode()).hexdigest()[:8]
    return {"parents": ids, "reason": f"Combines the features of {', '.join(ids)}.", "hypothesis": {
        "id": f"combo-{digest}",
        "question": f"Does combining {', '.join(ids)} beat the best of them ({best['id']}) on its own?",
        "baseline": baseline,
        "challenger": challenger,
        "submitted_by": "combination",
    }}


def _qualifies(result: dict) -> bool:
    challenger = result.get("challenger")
    return (result.get("verdict") == "real" and result.get("outcome") == "challenger_better"
            and isinstance(result.get("challenger_mae"), (int, float))
            and isinstance(challenger, dict) and challenger.get("model") in LEARNING_MODELS
            and isinstance(result.get("baseline"), dict))


def _same(first: dict | None, second: dict) -> bool:
    """Same configuration, ignoring feature order."""
    if not isinstance(first, dict):
        return False
    strip = lambda cfg: {**cfg, "features": sorted(cfg.get("features", []))}  # noqa: E731
    return strip(first) == strip(second)
