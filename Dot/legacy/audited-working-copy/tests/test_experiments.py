import json

import numpy as np
import pytest

from conftest import batch, idea, spec
from quantlab import experiment as lab_module
from quantlab.canon import sha256_json
from quantlab.experiment import ExperimentError, register, reproduce, run
from quantlab.accounting import idea_report
from quantlab.intake import submit
from quantlab.reviews import ingest_reviews

TODAY = "2015-06-01"


def trending_moves(dates, seed=5):
    rng = np.random.default_rng(seed)
    months = dates.astype("datetime64[M]").astype(int)
    blocks = (months - months[0]) // 9
    drift = np.where(rng.random(blocks.max() + 1) < 0.45, -0.0022, 0.0022)
    return drift[blocks] + rng.normal(0, 0.007, len(dates))


def test_full_run_is_recorded_and_reproducible(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    done = register(con, paths, spec(), today=TODAY)
    assert done["grade"] == "C"
    run_id = run(con, paths, done["id"])
    folder = paths.reports / run_id
    assert {p.name for p in folder.iterdir()} == {"report.json", "report.md", "report.html", "series.csv", "decisions.csv"}
    report = json.loads((folder / "report.json").read_text())
    assert sha256_json(report["result"]) == report["result_sha256"]
    assert report["result"]["checks"]["engines_agree"]["passed"]
    assert report["result"]["checks"]["lookahead"]["passed"]
    assert con.execute("SELECT COUNT(*) FROM trials").fetchone()[0] == 4
    assert con.execute("SELECT SUM(is_primary) FROM trials").fetchone()[0] == 1
    again = reproduce(con, paths, run_id)
    assert again["matches"] and again["identical"]
    assert con.execute("SELECT status FROM hypotheses").fetchone()[0] == "tested"


def test_planted_trend_is_found(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    seeded_lab["state"]["moves"] = trending_moves(seeded_lab["dates"])
    changed = spec(strategy={"key": "ma_timing", "params": {"lookback_months": 4}}, sensitivity={})
    run_id = run(con, paths, register(con, paths, changed, today=TODAY)["id"])
    result = json.loads((paths.reports / run_id / "report.json").read_text())["result"]
    assert result["verdict"]["code"] == "supported"
    assert result["inference"]["signal_shift_test"]["p_value"] < 0.02
    assert all(t["p_value"] < 0.02 for t in result["inference"]["no_trend_simulations"])


def test_benchmarks_are_matched(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    run_id = run(con, paths, register(con, paths, spec(), today=TODAY)["id"])
    metrics = json.loads((paths.reports / run_id / "report.json").read_text())["result"]["metrics"]
    assert metrics["volatility_matched"]["volatility"] == pytest.approx(metrics["strategy"]["volatility"], rel=1e-6)
    assert metrics["exposure_matched"]["average_exposure"] == pytest.approx(metrics["strategy"]["average_exposure"], abs=0.01)
    assert metrics["buy_and_hold"]["average_exposure"] == pytest.approx(1.0)


def test_registering_twice_changes_nothing(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    first = register(con, paths, spec(), today=TODAY)
    second = register(con, paths, spec(), today=TODAY)
    assert first["id"] == second["id"] and not second["new"]


def test_seen_history_cannot_be_called_confirmatory(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    with pytest.raises(ExperimentError, match="cannot be confirmatory"):
        register(con, paths, spec(stage="confirmatory", sensitivity={}), today=TODAY)
    late = {"start": "2008-01-01", "end": None}
    done = register(con, paths, spec(stage="confirmatory", window=late, sensitivity={}), today=TODAY)
    assert done["grade"] == "B"
    run(con, paths, done["id"])
    with pytest.raises(ExperimentError, match="already opened"):
        register(con, paths, spec(stage="confirmatory", window={"start": "2009-01-01", "end": None}, sensitivity={}), today=TODAY)


def test_picking_the_winner_of_a_search_is_graded_down(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    run(con, paths, register(con, paths, spec(), today=TODAY)["id"])
    winner = spec(strategy={"key": "ma_timing", "params": {"lookback_months": 10}})
    assert register(con, paths, winner, today=TODAY)["grade"] == "D"


def test_failed_runs_stay_in_the_history(seeded_lab, monkeypatch):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    done = register(con, paths, spec(), today=TODAY)

    def explode(*args):
        raise RuntimeError("boom")

    monkeypatch.setattr(lab_module, "analyse", explode)
    with pytest.raises(RuntimeError):
        run(con, paths, done["id"])
    row = con.execute("SELECT * FROM runs").fetchone()
    assert row["status"] == "failed" and "boom" in row["error"]
    assert idea_report(con)["failed_runs"] == 1


def test_blocked_and_unknown_ideas_cannot_run(lab):
    con, paths = lab["con"], lab["paths"]
    submit(con, batch(idea("S", universe={"kind": "todays_stock_list", "symbols": ["AAPL"]})))
    with pytest.raises(ExperimentError, match="survivorship"):
        register(con, paths, spec(), today=TODAY)
    with pytest.raises(ExperimentError, match="no hypothesis"):
        register(con, paths, spec(hypothesis="H-0099"), today=TODAY)
    accepted = register(con, paths, spec(accept_survivorship_bias=True), today=TODAY)
    assert accepted["grade"] == "D"


def test_untested_ideas_count_against_the_tested_one(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    run(con, paths, register(con, paths, spec(sensitivity={}), today=TODAY)["id"])
    alone = idea_report(con)["ideas"][0]
    submit(con, batch(*(idea(f"extra-{k}", universe={"kind": "single_instrument", "symbols": [f"S{k}"]}) for k in range(37))))
    crowd = idea_report(con)
    assert crowd["ideas_corrected_for"] == 38
    assert crowd["ideas"][0]["holm"] == pytest.approx(min(1.0, 38 * alone["p_value"]))


def test_codex_review_is_attached_to_the_exact_result(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    run_id = run(con, paths, register(con, paths, spec(sensitivity={}), today=TODAY)["id"])
    digest = con.execute("SELECT result_sha256 FROM runs").fetchone()[0]
    review = {
        "schema_version": "1.0", "reviewer": "codex", "run_id": run_id, "result_sha256": digest,
        "verdict": "request_changes", "reproduced": True, "summary": "One note.",
        "findings": [{"severity": "minor", "category": "costs", "statement": "s", "evidence": "e"}],
    }
    (paths.reviews / "good.json").write_text(json.dumps(review))
    (paths.reviews / "stale.json").write_text(json.dumps({**review, "result_sha256": "0" * 64}))
    outcomes = {o["file"]: o["accepted"] for o in ingest_reviews(con, paths)}
    assert outcomes == {"good.json": True, "stale.json": False}


def test_report_page_cannot_be_injected(lab):
    con, paths = lab["con"], lab["paths"]
    submit(con, batch(idea(title="</script><img src=x onerror=alert(1)>")))
    run_id = run(con, paths, register(con, paths, spec(sensitivity={}, name="<b>x</b></script>"), today=TODAY)["id"])
    page = (paths.reports / run_id / "report.html").read_text()
    assert "<img src=x" not in page and "<b>x</b>" not in page
    assert page.count("</script>") == 2


def test_cash_haircut_lowers_the_strategy_sharpe(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    run_id = run(con, paths, register(con, paths, spec(), today=TODAY)["id"])
    result = json.loads((paths.reports / run_id / "report.json").read_text())["result"]
    full, cut = result["sensitivity"]["cash_haircut"]["rows"]
    assert cut["cagr"] < full["cagr"] and cut["sharpe"] < full["sharpe"]
    assert cut["buy_and_hold_sharpe"] == pytest.approx(full["buy_and_hold_sharpe"], abs=1e-3)


def test_reproduction_notices_changed_code(seeded_lab, monkeypatch):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    run_id = run(con, paths, register(con, paths, spec(sensitivity={}), today=TODAY)["id"])
    assert reproduce(con, paths, run_id)["same_code"]
    monkeypatch.setattr(lab_module, "tree_sha256", lambda folder: "different")
    assert not reproduce(con, paths, run_id)["same_code"]
