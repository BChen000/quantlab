import csv
import json
import re

import numpy as np
import pytest

from conftest import batch, idea, spec
from quantlab.accounting import idea_report, latest_runs
from quantlab.data.cash import growth_from_monthly_bill
from quantlab.data.minutes import carried_mark_summary
from quantlab.dashboard import build_state, page
from quantlab.experiment import register, run
from quantlab.intake import submit
from quantlab.report import freshness_lines, markdown
from quantlab.reporting import evidence_summary, net_performance
from quantlab.reviews import import_review


def test_stale_mark_age_counts_unknown_leading_and_trailing():
    assert carried_mark_summary(np.array([0., 0., 1., 0., 0., 2., 0.])) == {
        "carried_minutes": 5, "max_known_age_minutes": 2,
        "leading_age_unknown_minutes": 2,
        "age_basis": "minutes after the latest positive-volume source bar",
    }
    assert carried_mark_summary(np.zeros(3))["max_known_age_minutes"] is None
    assert carried_mark_summary(np.ones(3))["max_known_age_minutes"] == 0


def test_cash_rate_carry_age_is_visible_in_export():
    days = np.array(["2020-01-30", "2020-02-29", "2020-03-31"], dtype="datetime64[D]")
    _, note = growth_from_monthly_bill(days, np.array(["2020-01"], dtype="datetime64[M]"), np.array([.001]))
    assert note["carried_month_details"] == [
        {"month": "2020-02", "source_month": "2020-01", "age_months": 1},
        {"month": "2020-03", "source_month": "2020-01", "age_months": 2},
    ]
    report = {"data": {"cash_notes": note, "cash": {"provider": "test", "symbol": "T-BILL"}},
              "result": {"window": {"data_first": "2020-01-30", "last": "2020-03-31"}}}
    assert "2020-03 (2 months old)" in freshness_lines(report)[0]
    assert "test T-BILL" in freshness_lines(report)[0]


def test_reproduction_evidence_and_loss_are_independent():
    metrics = {"strategy": {"cagr": -.0076, "cost_drag_per_year": .01}, "buy_and_hold": {"cagr": .03}}
    assert net_performance(metrics, "executable")["status"] == "loss"
    assert "not executable" in net_performance(metrics, "reference")["basis"]


def test_reporting_state_matches_frozen_export_until_review_or_family_changes(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    # conftest mocks every source, and paths is a fresh synthetic directory.
    run_id = run(con, paths, register(con, paths, spec(sensitivity={}), today="2015-06-01")["id"])
    folder = paths.reports / run_id
    report = json.loads((folder / "report.json").read_text())
    frozen = report["reporting"]
    state = build_state(con, paths)
    current = state["results"][0]["reporting"]
    assert frozen["statistics"] == current["statistics"]
    assert frozen["net_performance"] == current["net_performance"]
    assert "no independent reproduction" in frozen["reproduction"]["status"]
    assert frozen["statistics"]["multiplicity"]["family_size"] == 1
    md = (folder / "report.md").read_text()
    assert "Raw main-test verdict" in md and "Reproduction (" in md and "Net economic performance:" in md
    assert "BY =" in md and "Holm =" in md
    report["result"]["metrics"]["exposure_matched"].update(
        alpha_t_stat=None, alpha_p_value=None,
        alpha_inference_reason="zero_or_numerically_unresolved_residual_variance"
    )
    assert "Same average exposure: Secondary alpha regression" in markdown(report)
    assert "zero_or_numerically_unresolved_residual_variance" in markdown(report)
    html = (folder / "report.html").read_text()
    embedded = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', html, re.S).group(1))
    assert embedded["report"]["reporting"] == frozen
    assert "strategy_exposure" in next(csv.reader((folder / "series.csv").open()))
    state_html = page(state)
    snapshot = json.loads(re.search(r'<script type="application/json" id="state">(.*?)</script>', state_html, re.S).group(1))
    assert snapshot["results"][0]["reporting"] == current
    unchanged = (folder / "report.json").read_bytes()
    review = {"schema_version": "1.0", "reviewer": "codex", "run_id": run_id,
              "result_sha256": report["result_sha256"], "verdict": "request_changes",
              "reproduced": True, "summary": "Synthetic reproduction, not an endorsement.",
              "findings": []}
    import_review(con, json.dumps(review).encode(), "synthetic.json")
    changed = build_state(con, paths)["results"][0]["reporting"]
    assert changed["reproduction"]["status"] == "independent reproduction reported"
    assert changed["reproduction"]["reviews"][0]["verdict"] == "request_changes"
    assert (folder / "report.json").read_bytes() == unchanged


def test_adjusted_p_is_only_attributed_to_selected_run(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    rid = run(con, paths, register(con, paths, spec(sensitivity={}), today="2015-06-01")["id"])
    r = latest_runs(con)[0]
    account = idea_report(con)
    selected = account["ideas"][0]
    selected.update(by=.402, holm=.402, p_value=.0103, survives=False)
    account["ideas_corrected_for"] = 39
    primary = {"p_value": .0103, "difference": .0263, "low": .001, "high": .056, "alpha": .05}
    ev = evidence_summary(con, r, account, primary)["statistics"]
    assert ev["raw_two_sided_p"] == .0103 and ev["multiplicity"]["holm_adjusted_p"] == .402
    assert ev["status"] == "does not survive multiplicity correction"
    assert ev["multiplicity"]["family_size"] == 39
    selected["best_run"] = "R-other"
    ev = evidence_summary(con, r, account, primary)["statistics"]
    assert ev["multiplicity"]["holm_adjusted_p"] is None
    assert ev["status"] == "not selected for hypothesis-stage correction"
    ev = evidence_summary(con, r, account, {**primary, "p_value": None})["statistics"]
    assert ev["status"] == "primary test undefined" and ev["multiplicity"]["by_adjusted_p"] is None
    ev = evidence_summary(con, {**r, "track": "reference"}, account, primary)["statistics"]
    assert ev["status"] == "reference only; excluded from evidence"

