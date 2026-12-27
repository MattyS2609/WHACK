"""Builds and writes the research report (latest.json for the dashboard, latest.md to read)."""

import json
from datetime import datetime, timezone

from data.contracts import DOMESTIC_LEAGUES
from research import config
from research.consistency import check as consistency_check
from research.findings import error_findings
from research.hypotheses import describe
from research.statistics import money

PRIMARY_QUESTION = ("How accurately can historical player performance and market-value trajectories "
                    "predict current and future football player valuations?")

LIMITATIONS = [
    "The target is the next recorded Transfermarkt valuation within 365 days of a season's cutoff: "
    "a crowd-sourced estimate, not a transfer fee.",
    "Domestic leagues: " + ", ".join(f"{name} ({code})" for code, name in DOMESTIC_LEAGUES.items())
    + ". Continental and international games are kept for context only; players without a domestic league "
    "that season are grouped as 'unknown'.",
    "Position is the player's listed profile position, used to group errors and split H4's models; "
    "it may differ from the role they played in older seasons.",
    "Repeated observations of one player are correlated, so confidence intervals and the permutation test "
    "resample or swap whole players. The shuffled-target chance baseline shuffles within seasons and is "
    "descriptive only.",
    "Holm correction spans every hypothesis in this report, so adding hypotheses can change earlier verdicts.",
    "Model settings are fixed defaults, not tuned. A losing XGBoost or Random Forest result means these "
    "settings did not help, not that no model could.",
    "The final season is reported for confirmation only and was never used for any choice or verdict.",
]


def build_report(results: list[dict], experiments: list[dict], data_info: dict) -> dict:
    """Assemble the report. `results` must already be finalized (Holm + verdicts)."""
    best = min(experiments, key=lambda e: e["walk_forward"]["mae_eur"]) if experiments else None
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "question": PRIMARY_QUESTION,
        "data": data_info,
        "protocol": {
            "walk_forward_test_seasons": config.WALK_FORWARD_SEASONS,
            "final_season": config.FINAL_SEASON,
            "training_rule": "For each test season, train only on earlier seasons whose target valuation "
                             "was observed on or before that season's feature cutoff.",
            "bootstrap_samples": config.BOOTSTRAP_SAMPLES,
            "permutations": config.PERMUTATIONS,
            "significance_test": "Paired permutation test: for each player, randomly swap which model's errors "
                                 "are which; p is the share of swaps doing at least as well as the real result.",
            "chance_baseline": "Shuffled-target improvement per hypothesis, reported as evidence of how large "
                               "a gap chance alone produces.",
            "alpha": config.ALPHA,
            "seed": config.SEED,
            "verdict_rule": {
                "real": "Holm-adjusted p < 0.05, the 95% interval excludes zero, and the challenger wins "
                        "at least two thirds of test seasons.",
                "lucky": "Looks better (better average or raw p < 0.05) but fails any check above.",
                "rejected": "The same checks in reverse: Holm-adjusted reverse p < 0.05, the 95% interval is "
                            "entirely below zero, and the baseline wins at least two thirds of test seasons.",
                "inconclusive": "Neither side is reliably better.",
            },
        },
        "summary": {v: sum(r["verdict"] == v for r in results) for v in ("real", "lucky", "rejected", "inconclusive")},
        "results": results,
        "experiments": [{k: e[k] for k in ("id", "label", "config", "walk_forward", "final_holdout")}
                        for e in experiments],
        "best_model": None if best is None else {
            "experiment": best["id"],
            "label": best["label"],
            "selected_by": "Lowest walk-forward MAE across all experiments; the final season was not used.",
            "walk_forward": best["walk_forward"],
            "final_holdout": best["final_holdout"],
            "breakdowns": best["breakdowns"],
            "feature_importance": best["feature_importance"],
        },
        "error_findings": error_findings(best),
        "consistency": consistency_check(results),
        "limitations": LIMITATIONS,
    }


def write_report(report: dict, json_path=None, md_path=None) -> None:
    json_path, md_path = json_path or config.REPORT_JSON, md_path or config.REPORT_MD
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    md_path.write_text(render_markdown(report))


def load_report(json_path=None) -> dict | None:
    json_path = json_path or config.REPORT_JSON
    return json.loads(json_path.read_text()) if json_path.is_file() else None


def render_markdown(report: dict) -> str:
    lines = [
        "# Research report: player valuation",
        "",
        f"Generated {report['generated_at']}. Research question: *{report['question']}*",
        "",
        f"Data: {report['data'].get('rows', '?'):,} predictions for {report['data'].get('players', '?'):,} players. "
        f"Walk-forward test seasons: {', '.join(report['protocol']['walk_forward_test_seasons'])}; "
        f"final confirmation season: {report['protocol']['final_season']}.",
        "",
        "## Verdicts",
        "",
        "| ID | Question | Verdict | Challenger improvement | 95% CI | Seasons won | Adjusted p |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in report["results"]:
        lines.append(
            f"| {r['id']} | {r['question']} | **{r['verdict']}** | {money(r['improvement_eur'])} | "
            f"{money(r['ci_95'][0])} to {money(r['ci_95'][1])} | {r['seasons_won']} | {r['p_adjusted']:.3f} |")
    lines += ["", "For valuation comparisons, improvement is baseline MAE minus challenger MAE. "
              "External value-gain comparisons use challenger gain minus baseline gain. "
              "Positive improvement always favours the challenger.", ""]
    for r in report["results"]:
        if r.get("source") == "external":
            lines += [f"### {r['id']}: {r['question']}", "",
                      f"- Metric: {r['metric']}; positive improvement favours the challenger.",
                      f"- {r['explanation']}", f"- Significance method: {r['p_value_method']}",
                      "- External comparison: final-season and shuffled-target evidence not supplied.", ""]
            continue
        f = r["final_holdout"]
        lines += [
            f"### {r['id']}: {r['question']}",
            "",
            f"- Baseline: {r['baseline_label']}, MAE {money(r['baseline_mae'])}, RMSE {money(r['baseline_rmse'])}",
            f"- Challenger: {r['challenger_label']}, MAE {money(r['challenger_mae'])}, RMSE {money(r['challenger_rmse'])}",
            f"- {r['explanation']}",
            f"- Final season {f['season']} (confirmation only): baseline {money(f['baseline_mae'])}, "
            f"challenger {money(f['challenger_mae'])}.",
            "",
        ]
    best = report.get("best_model")
    if best:
        lines += [
            "## Most accurate approach",
            "",
            f"{best['label']}: walk-forward MAE {money(best['walk_forward']['mae_eur'])}, "
            f"final season MAE {money(best['final_holdout']['mae_eur'])}. {best['selected_by']}",
            "",
            "### Where it errs",
            "",
        ]
        for group, rows in best["breakdowns"].items():
            lines += [f"**By {group.replace('_', ' ')}**", "", "| Group | Rows | MAE | Mean error (bias) |",
                      "| --- | --- | --- | --- |"]
            for label, m in rows.items():
                lines.append(f"| {label} | {m['rows']:,} | {money(m['mae_eur'])} | {money(m['mean_error_eur'])} |")
            lines.append("")
        if best["feature_importance"]:
            lines += ["### Feature importance (MAE increase when shuffled)", "", "| Feature | MAE increase |",
                      "| --- | --- |"]
            lines += [f"| {item['feature']} | {money(item['mae_increase_eur'])} |" for item in best["feature_importance"]]
            lines.append("")
    consistency = report.get("consistency")
    if consistency:
        lines += ["## Consistency across hypotheses", "",
                  "All checks passed." if consistency["ok"] else "**Some checks failed.**", "",
                  "| Check | Result | Detail |", "| --- | --- | --- |"]
        lines += [f"| {c['name'].replace('_', ' ')} | {'pass' if c['passed'] else 'FAIL'} | {c['detail']} |"
                  for c in consistency["checks"]] + [""]
    findings = report.get("error_findings") or []
    if findings:
        lines += ["## Systematic errors", "",
                  "Where the best model's walk-forward errors concentrate (groups under 100 predictions are skipped).", ""]
        lines += [f"- {item['text']}" for item in findings] + [""]
    lines += ["## Limitations", ""] + [f"- {item}" for item in report["limitations"]] + [""]
    return "\n".join(lines)


def experiment_label(cfg: dict) -> str:
    label = describe(cfg)
    return label[0].upper() + label[1:]
