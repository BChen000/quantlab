import json
import math
import shutil
import sqlite3
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from conftest import batch, freeze_current_ideas, idea, random_market, spec
from quantlab.accounting import directional_p, idea_report
from quantlab.analysis import analyse
from quantlab.cli import main
from quantlab.dashboard import build_state
from quantlab.engine import Execution, run_event, run_vector
from quantlab.experiment import ExperimentError, register, reproduce, run
from quantlab.intake import IntakeError, submit
from quantlab.planning import draft_plan, freeze_plan_file, latest_plan
from quantlab.replay import git
from quantlab.report import markdown
from quantlab.reviews import import_archive, list_findings, respond_from_file
from quantlab.stats.metrics import summarize
from quantlab.stats.sharpe_test import sharpe_difference_test
from quantlab.stats.timing import monthly_schedule
from quantlab.strategies import get_strategy

ROOT = Path(__file__).resolve().parents[1]
TODAY = "2015-06-01"


def bare(**changes):
    return spec(sensitivity={}, **changes)


@pytest.mark.parametrize("fill", ["next_open", "next_close", "same_close"])
@pytest.mark.parametrize("basis", ["total_return", "price"])
def test_f0001_simulations_replay_the_executed_strategy(fill, basis):
    data = random_market(31)
    rules = {"fill": fill, "half_spread_bps": 20, "slippage_bps": 30}
    rule = {"key": "ma_timing", "params": {"lookback_months": 5, "signal_price": basis}}
    for start in (None, "2003-02-15"):
        plan = bare(execution=rules, strategy=rule, window={"start": start, "end": None})
        out = analyse(plan, data).payload["inference"]
        for simulated in out["no_trend_simulations"]:
            assert simulated["observed_sharpe_difference"] == pytest.approx(out["primary_test"]["difference"], abs=1e-10)
        assert out["signal_shift_test"]["observed_sharpe"] == pytest.approx(out["primary_test"]["strategy_sharpe"], abs=1e-10)


def test_f0001_simulated_signals_equal_the_real_decisions():
    data = random_market(32)
    params = {"lookback_months": 7, "signal_price": "price"}
    targets = get_strategy("ma_timing").decide(data, params)[:, 0]
    rows = np.flatnonzero(~np.isnan(targets))
    plan = monthly_schedule(data, params, Execution(), int(rows[3]))
    assert plan.positions(plan.before * plan.after).tolist() == targets[rows[3:]].tolist()


def test_f0001_simulations_are_left_out_when_they_would_not_match():
    data = random_market(33)
    rule = {"key": "ma_timing", "params": {"lookback_months": 5, "offset_days": 4}}
    out = analyse(bare(strategy=rule), data).payload["inference"]
    assert "no_trend_simulations" not in out
    assert out["signal_shift_test"]["basis"] == "daily returns"
    assert "timing_tests_omitted" in out
    with pytest.raises(ValueError):
        monthly_schedule(data, rule["params"], Execution(), 200)


def test_f0002_trial_length_equals_the_test_input(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    grid = {"rule_params": {"lookback_months": [6, 12, 48]}}
    run_id = run(con, paths, register(con, paths, spec(sensitivity=grid), today=TODAY)["id"])
    result = json.loads((paths.reports / run_id / "report.json").read_text())["result"]
    rows = con.execute(
        "SELECT t.*, w.scope, w.first_decision FROM trials t JOIN trial_windows w ON w.trial_id = t.id ORDER BY t.id"
    ).fetchall()
    assert [r["scope"] for r in rows] == ["registered_window", "comparison_window", "comparison_window"]
    assert rows[0]["is_primary"] and rows[0]["periods"] == result["inference"]["primary_test"]["periods_used"]
    assert rows[0]["first_decision"] == result["window"]["first_decision"] < rows[1]["first_decision"]
    assert rows[1]["periods"] < rows[0]["periods"]


def test_f0003_alpha_reaches_the_interval_the_verdict_and_the_page():
    rng = np.random.default_rng(41)
    base = rng.normal(0.005, 0.04, 400)
    better = base + rng.normal(0.0024, 0.02, 400)
    outs = {a: sharpe_difference_test(better, base, 12, 3, 4000, 0, a) for a in (0.01, 0.05, 0.2, 0.4)}
    widths = [outs[a]["high"] - outs[a]["low"] for a in (0.01, 0.05, 0.2, 0.4)]
    assert widths == sorted(widths, reverse=True) and widths[0] > 1.5 * widths[2]
    assert len({o["p_value"] for o in outs.values()}) == 1
    for alpha, out in outs.items():
        assert out["level"] == pytest.approx(1 - alpha)
        assert (out["low"] > 0) == (out["p_value"] <= alpha)
    p = outs[0.05]["p_value"]
    assert 0.05 < p < 0.4 and outs[0.05]["low"] < 0 < outs[0.4]["low"]


def test_f0003_the_same_run_changes_verdict_only_through_alpha(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    first = spec()
    base = run(con, paths, register(con, paths, bare(), today=TODAY)["id"])
    p = json.loads((paths.reports / base / "report.json").read_text())["result"]["inference"]["primary_test"]
    loose = min(0.49, math.ceil(p["p_value"] * 100) / 100 + 0.02)
    if p["p_value"] >= loose:
        pytest.skip("the synthetic difference is too small")
    changed = bare(inference={**first["inference"], "alpha": loose})
    other = run(con, paths, register(con, paths, changed, today=TODAY)["id"])
    report = json.loads((paths.reports / other / "report.json").read_text())
    assert report["result"]["verdict"]["code"] != "inconclusive"
    assert report["result"]["inference"]["primary_test"]["p_value"] == p["p_value"]
    assert report["result"]["inference"]["bootstrap"]["buy_and_hold"]["level"] == pytest.approx(1 - loose)
    assert f"{1 - loose:.0%} interval" in markdown(report) and "95% interval" not in markdown(report)
    row = con.execute("SELECT * FROM run_tests WHERE run_id = ?", (other,)).fetchone()
    assert row["alpha"] == loose and row["tail"] == "two-sided, symmetric"


def test_f0003_too_few_repetitions_for_alpha_are_refused(seeded_lab):
    strict = bare(inference={**spec()["inference"], "alpha": 0.001})
    with pytest.raises(ExperimentError, match="more bootstrap repetitions"):
        register(seeded_lab["con"], seeded_lab["paths"], strict, today=TODAY)


def test_f0004_one_sided_p_values_come_from_signed_draws():
    rng = np.random.default_rng(42)
    base = rng.normal(0.004, 0.03, 150)
    lottery = 0.7 * base - 0.004 + 0.02 * rng.exponential(1.0, 150) ** 1.8 * (rng.random(150) < 0.25)
    out = sharpe_difference_test(lottery, base, 12, 1, 6000, 0)
    mirrored = sharpe_difference_test(base, lottery, 12, 1, 6000, 0)
    halved = out["p_value"] / 2 if out["difference"] > 0 else 1 - out["p_value"] / 2
    assert abs(out["p_value_greater"] - halved) > 0.02
    assert out["p_value_greater"] == pytest.approx(mirrored["p_value_less"], abs=1e-9)
    assert out["p_value_greater"] + out["p_value_less"] == pytest.approx(1, abs=0.001)
    assert out["p_value"] == mirrored["p_value"]


def test_f0004_idea_p_value_is_never_smaller_than_either_tail_allows():
    assert directional_p(0.04, 0.03, 0.2) == 0.06
    assert directional_p(0.04, 0.01, 0.2) == 0.04
    assert directional_p(0.04, 0.99, -0.2) == 1.0


def test_f0005_plan_must_list_every_idea_and_explain_skips(lab):
    con = lab["con"]
    submit(con, batch(idea("A"), idea("B", family="momentum"), idea("C", data_needed=["options"], family="volatility")))
    plan = draft_plan(con, "December")
    assert [i["action"] for i in plan["ideas"]] == ["test", "test", "skip"]
    assert plan["primary_comparison"] == "sharpe_difference_vs_buy_and_hold"
    with pytest.raises(IntakeError, match="Missing: H-0003"):
        freeze_plan_file(con, {**plan, "ideas": plan["ideas"][:2]})
    silent = json.loads(json.dumps(plan))
    silent["ideas"][1].update(action="skip", reason=" ")
    with pytest.raises(IntakeError, match="needs a reason"):
        freeze_plan_file(con, silent)
    assert freeze_plan_file(con, plan) == {"id": "P-0001", "new": True}
    assert freeze_plan_file(con, plan) == {"id": "P-0001", "new": False}
    with pytest.raises(Exception, match="append-only"):
        con.execute("UPDATE test_plan_items SET action = 'test'")
    assert idea_report(con)["ideas_corrected_for"] == 3


def test_f0005_overlapping_ideas_are_mapped(lab):
    con = lab["con"]
    submit(con, batch(idea("A"), idea("B", claim="Something else entirely about calendars.", signal={"definition": "Buy on the first day.", "parameters": []}), idea("C", universe={"kind": "single_instrument", "symbols": ["GLD"]})))
    items = {i["external_id"]: i["overlaps_with"] for i in draft_plan(con, "Plan")["ideas"]}
    assert items == {"A": ["H-0002"], "B": ["H-0001"], "C": []}


def test_f0005_confirmatory_runs_need_the_plan(lab):
    con, paths = lab["con"], lab["paths"]
    submit(con, batch(idea("A"), idea("B", family="momentum")))
    late = bare(stage="confirmatory", window={"start": "2008-01-01", "end": None})
    with pytest.raises(ExperimentError, match="no frozen test plan"):
        register(con, paths, late, today=TODAY)
    plan = draft_plan(con, "Plan")
    plan["ideas"][0].update(action="skip", reason="Not worth the data")
    freeze_plan_file(con, plan)
    with pytest.raises(ExperimentError, match="says to skip H-0001"):
        register(con, paths, late, today=TODAY)
    second = {**late, "hypothesis": "H-0002"}
    with pytest.raises(ExperimentError, match="fixes alpha"):
        register(con, paths, {**second, "inference": {**second["inference"], "alpha": 0.1}}, today=TODAY)
    assert register(con, paths, second, today=TODAY)["grade"] == "B"
    submit(con, batch(idea("C", family="value")))
    assert latest_plan(con)["unplanned"] == ["H-0003"]


def test_f0005_exploratory_and_confirmatory_results_stay_apart(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    run(con, paths, register(con, paths, bare(), today=TODAY)["id"])
    late = bare(stage="confirmatory", window={"start": "2008-01-01", "end": None}, strategy={"key": "ma_timing", "params": {"lookback_months": 24}})
    with pytest.raises(ExperimentError, match="already opened"):
        register(con, paths, late, today=TODAY)
    submit(con, batch(idea("M", family="momentum", claim="Another idea about buying winners.")))
    freeze_current_ideas(con, "Second")
    run(con, paths, register(con, paths, {**late, "hypothesis": "H-0002"}, today=TODAY)["id"])
    rows = idea_report(con)["ideas"]
    assert [(r["stage"], r["hypothesis"], r["tests"]) for r in rows] == [("confirmatory", "H-0002", 1), ("exploratory", "H-0001", 1)]


def test_f0006_replay_always_reports_the_code_version(seeded_lab, monkeypatch, capsys):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    run_id = run(con, paths, register(con, paths, bare(), today=TODAY)["id"])
    monkeypatch.setenv("QUANTLAB_ROOT", str(paths.root))
    assert main(["reproduce", run_id]) == 0
    assert "Code: the same as when it ran." in capsys.readouterr().out
    monkeypatch.setattr("quantlab.experiment.tree_sha256", lambda folder: "changed")
    assert main(["reproduce", run_id, "--current-only"]) == 0
    text = capsys.readouterr().out
    assert "bit for bit" in text and "Code: changed since it ran" in text


@pytest.mark.skipif(git(ROOT, "rev-parse", "04bab6a") is None, reason="needs the Git history")
@pytest.mark.parametrize("run_id", ["R-0001", "R-0004", "R-0005"])
def test_f0006_old_results_replay_with_their_original_code(run_id, tmp_path):
    from quantlab.db import connect
    from quantlab.paths import Paths

    paths = Paths(ROOT)
    if not paths.db.exists() or not any(paths.snapshots.glob("*.parquet")):
        pytest.skip("needs the delivered data")
    shutil.copy(paths.db, tmp_path / "copy.db")
    con = connect(tmp_path / "copy.db")
    if con.execute("SELECT 1 FROM runs WHERE id = ?", (run_id,)).fetchone() is None:
        pytest.skip("this history has no such run")
    out = reproduce(con, paths, run_id)
    reasons = {d["why"] for d in out["corrected"]}
    assert ("side tables fixed before version 1.0 was delivered" in reasons) == (run_id == "R-0001")
    assert out["matches"] and out["original_code"] == {"done": True, "commit": out["git_commit"], "identical": True}


@pytest.mark.skipif(git(ROOT, "rev-parse", "2b276aa") is None, reason="needs the Git history")
def test_f0006_original_code_replay_notices_a_wrong_result(tmp_path):
    from quantlab.db import connect
    from quantlab.paths import Paths
    from quantlab.replay import replay_original

    paths = Paths(ROOT)
    if not paths.db.exists() or not any(paths.snapshots.glob("*.parquet")):
        pytest.skip("needs the delivered data")
    shutil.copy(paths.db, tmp_path / "copy.db")
    con = connect(tmp_path / "copy.db")
    row = dict(con.execute("SELECT * FROM runs WHERE id = 'R-0003'").fetchone())
    stored = json.loads(con.execute("SELECT spec_json FROM experiments WHERE id = 'E-0001'").fetchone()[0])
    wrong = {**row, "result_sha256": "0" * 64}
    assert replay_original(con, paths, wrong, stored, stored["frozen"])["identical"] is False
    env = {**json.loads(row["environment_json"]), "code_sha256": "0" * 64}
    edited = {**row, "environment_json": json.dumps(env)}
    out = replay_original(con, paths, edited, stored, stored["frozen"])
    assert not out["done"] and "never committed" in out["reason"]


def test_f0007_daily_and_monthly_figures_are_labelled(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    run_id = run(con, paths, register(con, paths, bare(), today=TODAY)["id"])
    folder = paths.reports / run_id
    text = (folder / "report.md").read_text()
    assert "| Sharpe, daily returns |" in text and "on monthly returns" in text and "two-sided p" in text
    test = json.loads((folder / "report.json").read_text())["result"]["inference"]["primary_test"]
    assert test["strategy_sharpe"] - test["benchmark_sharpe"] == pytest.approx(test["difference"], abs=1e-8)
    page = (folder / "report.html").read_text()
    assert "Sharpe ratio, ${BASIS}" in page and "Sharpe difference on monthly returns" in page


def test_f0008_same_close_is_only_a_reference(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    execution = {"fill": "same_close", "half_spread_bps": 2, "slippage_bps": 3}
    late = {"start": "2008-01-01", "end": None}
    with pytest.raises(ExperimentError, match="cannot confirm"):
        register(con, paths, bare(stage="confirmatory", execution=execution, window=late), today=TODAY)
    run_id = run(con, paths, register(con, paths, bare(execution=execution), today=TODAY)["id"])
    state = build_state(con, paths)
    assert state["results"][0]["conclusion"] == "Reference history only" and state["accounting"]["ideas"] == []
    assert "Reference history, not a tradable result" in (paths.reports / run_id / "report.md").read_text()


@pytest.mark.parametrize("engine", ["fast", "account"])
def test_f0014_opening_fee_counts_when_trading_at_the_first_close(engine):
    data = random_market(43)
    decide = get_strategy("fixed_mix").decide
    params = {"weights": [1.0]}
    targets = decide(data, params)
    start = int(np.flatnonzero(~np.isnan(targets[:, 0]))[0])
    rules = Execution(fill="same_close", half_spread_bps=50, slippage_bps=50)
    out = run_vector(data, targets, rules, start) if engine == "fast" else run_event(data, decide, params, rules, start)
    free_rules = replace(rules, half_spread_bps=0, slippage_bps=0)
    free = run_vector(data, targets, free_rules, start)
    assert out.equity[0] == rules.initial_capital
    assert out.equity[-1] / out.equity[0] == pytest.approx(free.equity[-1] / free.equity[0] / 1.01, rel=1e-12)
    assert out.weights[0, 0] == pytest.approx(1.0)
    years = summarize(out, 252)["years"]
    assert summarize(out, 252)["final_value_of_1"] == pytest.approx(out.equity[-1] / rules.initial_capital)
    assert summarize(out, 252)["cagr"] == pytest.approx((out.equity[-1] / rules.initial_capital) ** (1 / years) - 1)


def test_f0014_matches_the_figure_in_the_audit():
    results = sorted((ROOT / "reports").glob("R-*/report.json"))
    found = [json.loads(p.read_text())["result"] for p in results if '"us_market_ma12' in p.read_text() or "US market" in p.read_text()]
    fixed = [r for r in found if r.get("payload_version") == "1.2"]
    if not fixed:
        pytest.skip("needs a delivered run made with version 1.2")
    assert fixed[-1]["metrics"]["strategy"]["cagr"] == pytest.approx(0.09823131358289428, abs=1e-10)


def test_the_real_audit_is_in_the_history_and_every_finding_is_answered(tmp_path):
    from quantlab.db import connect

    source = ROOT / "quantlab.db"
    if not source.exists():
        pytest.skip("needs the delivered database")
    with closing(sqlite3.connect(f"file:{source}?mode=ro", uri=True)) as live, closing(sqlite3.connect(tmp_path / "copy.db")) as copy:
        live.backup(copy)
    con = connect(tmp_path / "copy.db")
    answers = json.loads((ROOT / "audits" / "responses.json").read_text())
    reviews = {a["review_sha256"] for a in answers}
    marks = ", ".join("?" for _ in reviews)
    ids = {
        r["id"]
        for r in con.execute(
            f"SELECT f.id FROM findings f JOIN reviews v ON v.id = f.review_id WHERE v.payload_sha256 IN ({marks})",
            tuple(reviews),
        )
    }
    mine = [f for f in list_findings(con) if f["id"] in ids]
    first = [f for f in mine if f["run_id"] in ("R-0003", "R-0004")]
    assert len(answers) == len(mine) and len(first) == 14
    assert all(f["decision"] in ("fixed", "accepted", "disputed") and f["response"] for f in mine)


def test_answers_file_is_applied_once(seeded_lab, tmp_path):
    import zipfile

    con, paths = seeded_lab["con"], seeded_lab["paths"]
    run_id = run(con, paths, register(con, paths, bare(), today=TODAY)["id"])
    digest = con.execute("SELECT result_sha256 FROM runs").fetchone()[0]
    review = {
        "schema_version": "1.0", "reviewer": "codex", "run_id": run_id, "result_sha256": digest, "verdict": "approve",
        "reproduced": True, "summary": "s", "findings": [{"severity": "note", "category": "code", "statement": "s", "evidence": "e"}],
    }
    archive = tmp_path / "a.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("r.json", json.dumps(review))
    import_archive(con, paths, archive)
    key = con.execute("SELECT payload_sha256 FROM reviews").fetchone()[0]
    answers = [{"review_sha256": key, "position": 1, "decision": "fixed", "response": "Fixed in 1.2"}]
    assert respond_from_file(con, answers) == 1 and respond_from_file(con, answers) == 0
    assert list_findings(con)[0]["decision"] == "fixed"
