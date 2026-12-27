"""Run the research: every built-in and submitted hypothesis, then write the report.

    python -m research.run

Writes research/experiments/<id>.json, research/reports/latest.json and latest.md.
"""

import argparse
import json
import shutil
import threading
from datetime import datetime, timezone
from pathlib import Path

from research import config
from research.external import normalize_external_result
from research.analysis import feature_importance
from research.combine import propose_combination
from research.consistency import config_key, data_fingerprint
from research.data import file_sha256, load_research_data
from research.experiments import TARGET, ExperimentRun, save_experiment
from research.hypotheses import BUILTIN_HYPOTHESES, finalize, normalize_hypothesis, run_hypotheses
from research.report import build_report, experiment_label, load_report, write_report

_lock = threading.RLock()


def external_results() -> list[dict]:
    directory = config.REPORT_JSON.parent / "external"
    return [normalize_external_result(json.loads(p.read_text()))
            for p in sorted(directory.glob("R*.json"))]


def record_external_result(result: dict) -> dict:
    """Persist a validated comparison and reapply Holm to the whole current report.

    See research/README.md for the contract. Caller-supplied verdicts are rejected.
    Run the valuation report first. Replacing the same external id is idempotent.
    """
    normalized = normalize_external_result(result)
    with _lock:
        previous = load_report()
        if previous is None:
            raise ValueError("Run research.run before recording external results")
        if any(r["id"] == normalized["id"] and r.get("source") != "external"
               for r in previous["results"]):
            raise ValueError("id already belongs to a submitted valuation hypothesis")
        others = [r for r in previous["results"] if r["id"] != normalized["id"]]
        report = build_report(finalize(others + [normalized]),
                              [_full_record(e) for e in previous["experiments"]], previous["data"])
        directory = config.REPORT_JSON.parent / "external"
        directory.mkdir(parents=True, exist_ok=True)
        (directory / f"{normalized['id']}.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
        write_report(report)
    return next(r for r in report["results"] if r["id"] == normalized["id"])


def submitted_hypotheses(directory: Path | None = None) -> list[dict]:
    directory = directory or config.SUBMITTED_DIR
    if not directory.is_dir():
        return []
    return [json.loads(path.read_text()) for path in sorted(directory.glob("*.json"))]


def reset_submitted_hypotheses(data=None) -> dict:
    """Rebuild the active report with built-ins, then archive submitted hypotheses."""
    with _lock:
        report = run_research(hypotheses=BUILTIN_HYPOTHESES, write=True, data=data)
        submitted = sorted(config.SUBMITTED_DIR.glob("*.json")) if config.SUBMITTED_DIR.is_dir() else []
        archive = config.HISTORY_DIR / datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
        if submitted:
            archive.mkdir(parents=True, exist_ok=True)
            for path in submitted:
                shutil.move(str(path), str(archive / path.name))
        return {"report": report, "archived_count": len(submitted),
                "history_path": str(archive.relative_to(config.RESEARCH_DIR)) if submitted else None}


def experiment_record(run: ExperimentRun, data) -> dict:
    """Saved experiment: config, results, breakdowns and feature importance on the last test season."""
    record = run.to_record()
    last = run.config["test_seasons"][-1]
    features = run.config["features"]
    record["label"] = experiment_label(run.config)
    record["feature_importance"] = (
        feature_importance(run.models[last], data[data["season"] == last], features, TARGET) if features else [])
    record["feature_importance_season"] = last
    return record


def _data_info(training_path, data) -> dict:
    tested = data[data["season"].isin(config.WALK_FORWARD_SEASONS)]
    path = Path(training_path) if training_path else None
    return {
        "source": path.name if path else "in-memory data",
        "fingerprint": data_fingerprint(data),
        "sha256": file_sha256(path) if path and path.is_file() else None,
        "rows": int(len(tested)),
        "players": int(tested["player_id"].nunique()),
        "seasons_available": sorted(data["season"].unique().tolist()),
    }


def run_research(training_path=config.TRAINING_PATH, players_path=config.PLAYERS_PATH,
                 hypotheses: list[dict] | None = None, write: bool = True, data=None) -> dict:
    """Run all hypotheses (built-in plus submitted unless given) and return the report.

    Pass `data` (as returned by load_research_data) to skip loading from disk.
    """
    if data is None:
        data = load_research_data(training_path, players_path)
    else:
        training_path = None
    hypotheses = hypotheses if hypotheses is not None else BUILTIN_HYPOTHESES + submitted_hypotheses()
    raw_results, runs = run_hypotheses(hypotheses, data)
    _stamp(raw_results, data)
    records = [experiment_record(run, data) for run in runs.values()]
    with _lock:
        external = external_results()
        if {r["id"] for r in raw_results} & {r["id"] for r in external}:
            raise ValueError("Hypothesis id already belongs to an external result")
        report = build_report(finalize(raw_results + external), records, _data_info(training_path, data))
        if write:
            for record in records:
                save_experiment(record)
            write_report(report)
    return report


def run_submitted(raw_hypothesis: dict, training_path=config.TRAINING_PATH,
                  players_path=config.PLAYERS_PATH, data=None) -> dict:
    """Run one submitted hypothesis, save it, and re-judge the whole report with it included.

    Its p-value joins the Holm correction with every other hypothesis, so earlier
    verdicts can change. Returns the new hypothesis's judged result.
    """
    return run_batch([raw_hypothesis], training_path, players_path, data)[0]


def run_batch(raw_hypotheses: list[dict], training_path=config.TRAINING_PATH,
              players_path=config.PLAYERS_PATH, data=None) -> list[dict]:
    """Run several submitted hypotheses together and re-judge the whole report once.

    Every hypothesis is validated before anything runs; one invalid hypothesis, or
    two with the same configuration, rejects the batch (ValueError naming it). A
    configuration already in the report under another id is not rerun: its existing
    result is returned with `duplicate_of`. Experiments shared within the batch run once. All results join a single Holm correction with the rest of the report.
    Returns the batch's judged results, in order.
    """
    if not raw_hypotheses:
        raise ValueError("Submit at least one hypothesis")
    if len(raw_hypotheses) > config.MAX_BATCH:
        raise ValueError(f"Submit at most {config.MAX_BATCH} hypotheses per batch")
    reserved = {h["id"] for h in BUILTIN_HYPOTHESES} | {r["id"] for r in external_results()}
    hypotheses = []
    for raw in raw_hypotheses:
        label = raw.get("id", "?") if isinstance(raw, dict) else "?"
        try:
            hypothesis = normalize_hypothesis(raw, raw.get("submitted_by", "api"))
        except ValueError as error:
            raise ValueError(f"{label}: {error}") from error
        if hypothesis["id"] in reserved:
            raise ValueError(f"{hypothesis['id']} is a built-in or external result id; choose another id")
        if hypothesis["id"] in {h["id"] for h in hypotheses}:
            raise ValueError(f"{hypothesis['id']} appears more than once in the batch")
        key = config_key(hypothesis["baseline"], hypothesis["challenger"])
        twin = next((h for h in hypotheses if config_key(h["baseline"], h["challenger"]) == key), None)
        if twin:
            raise ValueError(f"{hypothesis['id']} has the same configuration as {twin['id']}")
        hypotheses.append(hypothesis)

    # A configuration already in the report under another id is not rerun: one test per question.
    existing = {config_key(r["baseline"], r["challenger"]): r for r in (load_report() or {}).get("results", [])
                if isinstance(r.get("baseline"), dict) and isinstance(r.get("challenger"), dict)}
    duplicates = {}
    for hypothesis in hypotheses:
        match = existing.get(config_key(hypothesis["baseline"], hypothesis["challenger"]))
        if match and match["id"] != hypothesis["id"]:
            duplicates[hypothesis["id"]] = {**match, "duplicate_of": match["id"], "requested_id": hypothesis["id"]}
    to_run = [h for h in hypotheses if h["id"] not in duplicates]
    if not to_run:
        return [duplicates[h["id"]] for h in hypotheses]
    if data is None:
        data = load_research_data(training_path, players_path)
    else:
        training_path = None
    raw_results, runs = run_hypotheses(to_run, data)
    _stamp(raw_results, data)
    records = [experiment_record(run, data) for run in runs.values()]

    ids = {h["id"] for h in to_run}
    with _lock:
        config.SUBMITTED_DIR.mkdir(parents=True, exist_ok=True)
        for hypothesis in to_run:
            (config.SUBMITTED_DIR / f"{hypothesis['id']}.json").write_text(json.dumps(hypothesis, indent=2) + "\n")
        for record in records:
            save_experiment(record)
        previous = load_report() or {}
        others = [r for r in previous.get("results", []) if r["id"] not in ids]
        known = {e["id"]: e for e in previous.get("experiments", [])}
        for record in records:
            known[record["id"]] = record
        experiments = [_full_record(e) for e in known.values()]
        report = build_report(finalize(others + raw_results), experiments, _data_info(training_path, data))
        write_report(report)
    judged = {r["id"]: r for r in report["results"]}
    return [duplicates.get(h["id"]) or judged[h["id"]] for h in hypotheses]


def _stamp(results: list[dict], data) -> None:
    """Record which data snapshot each result was computed on (checked by research.consistency)."""
    fingerprint = data_fingerprint(data)
    for result in results:
        result["data_fingerprint"] = fingerprint


def run_combination(training_path=config.TRAINING_PATH, players_path=config.PLAYERS_PATH, data=None) -> dict:
    """Combine the best real hypotheses in the report (research.combine) and test the result.

    Returns `{"parents", "reason", "result", "beats_best_parent"}`; `result` is None,
    with the reason, when no worthwhile combination exists. Raises ValueError before
    the first research run.
    """
    report = load_report()
    if report is None:
        raise ValueError("Run python -m research.run before combining hypotheses")
    proposal = propose_combination(report["results"])
    if proposal["hypothesis"] is None:
        return {"parents": proposal["parents"], "reason": proposal["reason"], "result": None,
                "beats_best_parent": False}
    result = run_batch([proposal["hypothesis"]], training_path, players_path, data)[0]
    return {"parents": proposal["parents"], "reason": proposal["reason"], "result": result,
            "beats_best_parent": result["verdict"] == "real"}


def _full_record(summary: dict) -> dict:
    """Experiments in the report are summaries; reload breakdowns and importance from disk."""
    path = config.EXPERIMENTS_DIR / f"{summary['id']}.json"
    return json.loads(path.read_text()) if path.is_file() else {**summary, "breakdowns": {}, "feature_importance": []}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=config.TRAINING_PATH)
    parser.add_argument("--players", type=Path, default=config.PLAYERS_PATH)
    args = parser.parse_args()
    report = run_research(args.data, args.players)
    for result in report["results"]:
        print(f"{result['id']}: {result['verdict'].upper():12} {result['explanation']}")
    print(f"Wrote {config.REPORT_JSON} and {config.REPORT_MD}")


if __name__ == "__main__":
    main()
