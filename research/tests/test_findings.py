from research.findings import error_findings


def _group(rows, mae, bias):
    return {"rows": rows, "players": rows, "mae_eur": mae, "rmse_eur": mae, "mean_error_eur": bias}


BEST = {"label": "baseline", "breakdowns": {
    "value_range": {"0-1m": _group(4000, 300_000, 50_000), "20m+": _group(500, 9_000_000, -2_000_000),
                    "1-5m": _group(3000, 1_000_000, 10_000)},
    "age_band": {"up to 21": _group(900, 1_500_000, -600_000), "31+": _group(800, 1_400_000, 700_000),
                 "22-25": _group(2000, 1_300_000, 0)},
    "league": {"GB1": _group(2000, 2_000_000, 0), "XX": _group(20, 90_000_000, 50_000_000)},
}}


def test_names_the_group_with_unusually_large_errors():
    texts = " ".join(f["text"] for f in error_findings(BEST))

    assert "20m+" in texts and "€9.00m" in texts


def test_reports_over_and_under_valuation_with_direction():
    findings = {(f["dimension"], f["group"], f["kind"]) for f in error_findings(BEST)}

    assert ("age_band", "31+", "overvalued") in findings
    assert ("value_range", "20m+", "undervalued") in findings


def test_small_groups_are_ignored():
    assert all(f["group"] != "XX" for f in error_findings(BEST))


def test_no_best_model_means_no_findings():
    assert error_findings(None) == []


def test_report_includes_error_findings():
    from research.report import build_report, render_markdown

    experiment = {"id": "exp-1", "label": "baseline", "config": {}, "walk_forward": {"mae_eur": 1.0},
                  "final_holdout": {"mae_eur": 1.0}, "breakdowns": BEST["breakdowns"], "feature_importance": []}
    report = build_report([], [experiment], {"rows": 1, "players": 1})

    assert report["error_findings"]
    assert "## Systematic errors" in render_markdown(report)


def test_unknown_groups_are_not_reported():
    best = {"breakdowns": {"league": {"GB1": _group(2000, 1_000_000, 0), "ES1": _group(2000, 1_100_000, 0),
                                      "unknown": _group(900, 5_000_000, 3_000_000)}}}

    assert error_findings(best) == []


def test_report_limitations_name_the_projects_leagues():
    from data.contracts import DOMESTIC_LEAGUES
    from research.report import LIMITATIONS

    text = " ".join(LIMITATIONS)
    assert all(name in text for name in DOMESTIC_LEAGUES.values())
    assert "PO1" not in text and "Serie A is not included" not in text
