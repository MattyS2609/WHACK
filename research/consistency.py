"""Consistency across hypotheses: one protocol, no repeats, and verdicts that agree.

Every model hypothesis must use the standard walk-forward seasons, the same data
snapshot, and one Holm correction across the whole report. A configuration is
tested once. Results that share an experiment must report identical errors, and
each outcome must agree with its own errors. External results (R1, R2) carry no
configurations, so only the Holm check applies to them.
"""

from __future__ import annotations

import hashlib
import json

import pandas as pd

from research import config
from research.statistics import holm

TOLERANCE_EUR = 1.0


def canonical_config(cfg: dict) -> dict:
    """A config with feature order removed for identity comparisons."""
    return {**cfg, "features": sorted(cfg.get("features", []))}


def config_key(baseline: dict, challenger: dict) -> str:
    """Identity of a comparison, ignoring feature order."""
    return json.dumps([canonical_config(baseline), canonical_config(challenger)], sort_keys=True)


def data_fingerprint(data: pd.DataFrame) -> str:
    """Short hash of the exact rows a run used, so results from different snapshots are detectable."""
    hashed = pd.util.hash_pandas_object(data.reset_index(drop=True), index=True).to_numpy()
    return hashlib.sha256(hashed.tobytes()).hexdigest()[:16]


def check(results: list[dict]) -> dict:
    """`{"ok": bool, "checks": [{"name", "passed", "detail"}]}` for the report's results."""
    models = [r for r in results if isinstance(r.get("baseline"), dict) and isinstance(r.get("challenger"), dict)]
    checks = [_seasons(models), _duplicates(models), _outcomes(models), _shared(models),
              _snapshot(models), _holm(results)]
    return {"ok": all(c["passed"] for c in checks), "checks": checks}


def _result(name: str, problems: list[str], ok_detail: str) -> dict:
    return {"name": name, "passed": not problems, "detail": "; ".join(problems[:5]) if problems else ok_detail}


def _seasons(models: list[dict]) -> dict:
    bad = [r["id"] for r in models
           if r["baseline"].get("test_seasons") != config.WALK_FORWARD_SEASONS
           or r["challenger"].get("test_seasons") != config.WALK_FORWARD_SEASONS]
    return _result("standard_test_seasons", [f"{rid} uses non-standard test seasons" for rid in bad],
                   f"All {len(models)} model hypotheses use {', '.join(config.WALK_FORWARD_SEASONS)}.")


def _duplicates(models: list[dict]) -> dict:
    seen, problems = {}, []
    for result in models:
        key = config_key(result["baseline"], result["challenger"])
        if key in seen:
            problems.append(f"{result['id']} repeats {seen[key]}")
        seen.setdefault(key, result["id"])
    return _result("no_duplicate_configurations", problems, "Every configuration was tested once.")


def _outcomes(models: list[dict]) -> dict:
    problems = []
    for r in models:
        gap = r["baseline_mae"] - r["challenger_mae"]
        if abs(gap - r["improvement_eur"]) > TOLERANCE_EUR:
            problems.append(f"{r['id']} improvement does not equal its MAE difference")
        if (r.get("outcome") == "challenger_better" and gap <= 0) or (r.get("outcome") == "baseline_better" and gap >= 0):
            problems.append(f"{r['id']} outcome {r['outcome']} contradicts its MAEs")
    return _result("outcomes_match_errors", problems, "Every outcome agrees with its baseline and challenger MAEs.")


def _shared(models: list[dict]) -> dict:
    errors, problems = {}, []
    for r in models:
        for side in ("baseline", "challenger"):
            key = json.dumps(canonical_config(r[side]), sort_keys=True)
            mae = r[f"{side}_mae"]
            if key in errors and abs(errors[key][1] - mae) > TOLERANCE_EUR:
                problems.append(f"{r['id']} {side} MAE differs from {errors[key][0]} for the same configuration")
            errors.setdefault(key, (r["id"], mae))
    return _result("shared_experiments_agree", problems,
                   f"{len(errors)} distinct configurations, each with one walk-forward error across hypotheses.")


def _snapshot(models: list[dict]) -> dict:
    prints = {r.get("data_fingerprint") for r in models if r.get("data_fingerprint")}
    unknown = [r["id"] for r in models if not r.get("data_fingerprint")]
    problems = [f"results come from {len(prints)} different data snapshots"] if len(prints) > 1 else []
    if unknown:
        problems.append(f"{len(unknown)} results do not record their data snapshot (rerun python -m research.run)")
    return _result("same_data_snapshot", problems, "Every model hypothesis used the same data snapshot.")


def _holm(results: list[dict]) -> dict:
    tested = [r for r in results if isinstance(r.get("p_value"), (int, float))]
    expected = holm([r["p_value"] for r in tested]) if tested else []
    problems = [f"{r['id']} adjusted p-value is not from one Holm correction over all {len(tested)} hypotheses"
                for r, p in zip(tested, expected) if abs(r.get("p_adjusted", -1) - p) > 1e-9]
    return _result("single_holm_correction", problems,
                   f"All {len(tested)} p-values are adjusted together (Holm).")
