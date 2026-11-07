"""Run the research: every built-in and submitted hypothesis, then write the report.

    python -m research.run

Writes research/experiments/<id>.json, research/reports/latest.json and latest.md.
"""

import argparse
import json
import threading
from pathlib import Path

from research import config
from research.analysis import feature_importance
from research.data import file_sha256, load_research_data
from research.experiments import TARGET, ExperimentRun, save_experiment
from research.hypotheses import BUILTIN_HYPOTHESES, finalize, normalize_hypothesis, run_hypotheses
from research.report import build_report, experiment_label, load_report, write_report

_lock = threading.Lock()


def submitted_hypotheses(directory: Path | None = None) -> list[dict]:
    directory = directory or config.SUBMITTED_DIR
    if not directory.is_dir():
        return []
    return [json.loads(path.read_text()) for path in sorted(directory.glob("*.json"))]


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
    records = [experiment_record(run, data) for run in runs.values()]
    report = build_report(finalize(raw_results), records, _data_info(training_path, data))
    if write:
        with _lock:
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
    hypothesis = normalize_hypothesis(raw_hypothesis, raw_hypothesis.get("submitted_by", "api"))
    if hypothesis["id"] in {h["id"] for h in BUILTIN_HYPOTHESES}:
        raise ValueError(f"{hypothesis['id']} is a built-in hypothesis; choose another id")
    if data is None:
        data = load_research_data(training_path, players_path)
    else:
        training_path = None
    raw_results, runs = run_hypotheses([hypothesis], data)
    records = [experiment_record(run, data) for run in runs.values()]

    with _lock:
        config.SUBMITTED_DIR.mkdir(parents=True, exist_ok=True)
        (config.SUBMITTED_DIR / f"{hypothesis['id']}.json").write_text(json.dumps(hypothesis, indent=2) + "\n")
        for record in records:
            save_experiment(record)
        previous = load_report() or {}
        others = [r for r in previous.get("results", []) if r["id"] != hypothesis["id"]]
        known = {e["id"]: e for e in previous.get("experiments", [])}
        for record in records:
            known[record["id"]] = record
        experiments = [_full_record(e) for e in known.values()]
        report = build_report(finalize(others + raw_results), experiments, _data_info(training_path, data))
        write_report(report)
    return next(r for r in report["results"] if r["id"] == hypothesis["id"])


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
