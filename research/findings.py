"""Systematic weaknesses of the best model, read from its error breakdowns (brief §5 Stage 4).

Descriptive only: a finding says where the walk-forward errors were concentrated,
not why. Groups with fewer than MIN_ROWS predictions are skipped as too noisy, and
"unknown" groups are skipped as not actionable.
"""

from research.statistics import money

MIN_ROWS = 100
HIGH_ERROR_RATIO = 1.25  # a group's MAE must exceed the overall MAE by 25% to be named
BIAS_SHARE = 0.25  # an average over- or under-valuation must reach 25% of the overall MAE
LABELS = {"position": "position", "value_range": "value range", "age_band": "age band", "league": "league"}


def error_findings(best_model: dict | None) -> list[dict]:
    """Plain-English findings: the highest-error group and the most biased group per dimension."""
    if not best_model:
        return []
    findings = []
    for dimension, groups in best_model.get("breakdowns", {}).items():
        eligible = {name: g for name, g in groups.items()
                    if g.get("rows", 0) >= MIN_ROWS and g.get("mae_eur") is not None and name.lower() != "unknown"}
        if len(eligible) < 2:
            continue
        rows = sum(g["rows"] for g in eligible.values())
        overall = sum(g["mae_eur"] * g["rows"] for g in eligible.values()) / rows
        label = LABELS.get(dimension, dimension.replace("_", " "))

        name, worst = max(eligible.items(), key=lambda item: item[1]["mae_eur"])
        if worst["mae_eur"] >= HIGH_ERROR_RATIO * overall:
            findings.append(_finding(dimension, name, "highest_error", worst, worst["mae_eur"],
                                     f"Errors are largest for {label} {name}: MAE {money(worst['mae_eur'])} against "
                                     f"{money(overall)} across all {label}s ({worst['rows']:,} predictions)."))

        name, biased = max(eligible.items(), key=lambda item: abs(item[1]["mean_error_eur"]))
        bias = biased["mean_error_eur"]
        if abs(bias) >= BIAS_SHARE * overall:
            kind = "overvalued" if bias > 0 else "undervalued"
            findings.append(_finding(dimension, name, kind, biased, bias,
                                     f"The best model {kind} {label} {name} by {money(abs(bias))} on average "
                                     f"({biased['rows']:,} predictions)."))
    return findings


def _finding(dimension: str, group: str, kind: str, stats: dict, value: float, text: str) -> dict:
    return {"dimension": dimension, "group": group, "kind": kind, "rows": int(stats["rows"]),
            "value_eur": float(value), "text": text}
