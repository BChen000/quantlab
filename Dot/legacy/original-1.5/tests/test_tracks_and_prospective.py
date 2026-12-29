import json
from datetime import date, datetime, timezone

import numpy as np
import pytest

from conftest import bars_frame, batch, bills_frame, freeze_current_ideas, idea, spec
from quantlab.accounting import idea_report, latest_runs
from quantlab.data import providers
from quantlab.data.calendar import nyse_sessions
from quantlab.data.providers import Fetched
from quantlab.experiment import ExperimentError, register, register_forward, reproduce, run
from quantlab.instruments import classify, market_of
from quantlab.intake import submit
from quantlab.prospective import (
    NotReady,
    execution_deadline,
    forward_spec,
    last_finished_session,
    month_end_sessions,
    progress,
    record_decisions,
)
from quantlab.strategies import registry

SESSIONS = nyse_sessions(date(1995, 1, 3), date(2020, 12, 31))
MOVES = np.random.default_rng(21).normal(0.0003, 0.01, len(SESSIONS))


def evening(text: str) -> datetime:
    return datetime.fromisoformat(text + "T23:30:00+00:00")


@pytest.fixture
def moving(lab, monkeypatch):
    clock = {"until": "2015-06-01", "moves": MOVES.copy(), "bills_until": None, "downloads": 0}

    def bars(symbol):
        clock["downloads"] += 1
        keep = SESSIONS <= np.datetime64(clock["until"])
        meta = {"price_basis": "split_adjusted", "instrument": "ETF"}
        return Fetched(bars_frame(SESSIONS[keep], clock["moves"][keep]), "bars", "NYSE", "https://example.test/y", b"y", meta)

    def bills(symbol):
        last = clock["bills_until"] or clock["until"][:7]
        return Fetched(bills_frame("1994-12", last), "monthly_returns", "monthly", "https://example.test/b", b"b", {})

    monkeypatch.setitem(providers.PROVIDERS, "yahoo", bars)
    monkeypatch.setitem(providers.PROVIDERS, "french_latest", bills)
    submit(lab["con"], batch(idea()))
    freeze_current_ideas(lab["con"])
    return {**lab, "clock": clock}


def live_spec(**changes):
    out = spec(sensitivity={}, **changes)
    out["data"]["asset"]["provider"] = "yahoo"
    out["data"]["cash"]["provider"] = "french_latest"
    return out


def walk(lab, first, last, skip=()):
    for day in month_end_sessions(first, last, "NYSE"):
        if day.isoformat() in skip:
            continue
        lab["clock"]["until"] = day.isoformat()
        record_decisions(lab["con"], lab["paths"], evening(day.isoformat()))


def test_tracks():
    base = spec()
    assert classify(base)[0] == "executable"
    assert classify({**base, "execution": {**base["execution"], "fill": "same_close"}})[0] == "reference"
    for provider, symbol in (("yahoo", "^GSPC"), ("yahoo", "ES=F"), ("french_pinned", "US")):
        changed = json.loads(json.dumps(base))
        changed["data"]["asset"] = {"provider": provider, "symbol": symbol}
        assert classify(changed)[0] == "reference"
    assert classify(base, {"instrument": "MUTUALFUND"})[0] == "reference"
    assert market_of("spy") == market_of("^GSPC") == market_of("US") == "us_equities"
    assert market_of("BTC-USD") != market_of("SPY")


def test_reference_runs_never_reach_the_correction_or_a_claim(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    history = spec(sensitivity={}, execution={"fill": "same_close", "half_spread_bps": 2, "slippage_bps": 3})
    done = register(con, paths, history, today="2015-06-01")
    assert done["track"] == "reference"
    run_id = run(con, paths, done["id"])
    out = idea_report(con)
    assert con.execute("SELECT status FROM hypotheses").fetchone()[0] == "registered"
    assert out["ideas"] == [] and [r["id"] for r in out["reference_runs"]] == [run_id]
    page = (paths.reports / run_id / "report.md").read_text()
    assert "Reference history, not a tradable result" in page
    with pytest.raises(ExperimentError, match="cannot confirm"):
        register(con, paths, {**history, "stage": "confirmatory", "window": {"start": "2008-01-01", "end": None}}, today="2015-06-01")


def test_confirmatory_specs_cannot_search(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    with pytest.raises(ExperimentError, match="tests one rule"):
        register(con, paths, spec(stage="confirmatory", window={"start": "2008-01-01", "end": None}), today="2015-06-01")


def test_calendar_helpers():
    assert [str(d) for d in month_end_sessions("2027-01-01", "2027-05-31", "NYSE")] == ["2027-01-29", "2027-02-26", "2027-03-31", "2027-04-30", "2027-05-28"]
    assert last_finished_session(evening("2026-12-23"), "NYSE") == date(2026, 12, 23)
    assert last_finished_session(datetime(2026, 12, 23, 15, tzinfo=timezone.utc), "NYSE") == date(2026, 12, 22)
    assert last_finished_session(evening("2026-12-25"), "NYSE") == date(2026, 12, 24)
    assert execution_deadline(date(2026, 12, 31), "next_open", "NYSE") == datetime(2027, 1, 4, 14, 30, tzinfo=timezone.utc)
    assert execution_deadline(date(2027, 6, 30), "next_close", "NYSE") == datetime(2027, 7, 1, 20, 0, tzinfo=timezone.utc)


def test_forward_spec_starts_at_the_next_month_end_and_drops_searches():
    out = forward_spec(spec(), 60, date(2026, 12, 23))
    assert out["window"] == {"start": "2026-12-31", "end": "2031-12-31"}
    assert forward_spec(spec(), 36, date(2026, 12, 31))["window"] == {"start": "2027-01-29", "end": "2030-01-31"}
    assert out["stage"] == "confirmatory" and out["sensitivity"] == {}
    assert out["data"]["asset"]["provider"] == "yahoo" and out["data"]["cash"]["provider"] == "french_latest"
    with pytest.raises(ValueError):
        forward_spec(spec(), 12, date(2026, 12, 23))


def test_forward_test_from_registration_to_grade_a(moving):
    con, paths, clock = moving["con"], moving["paths"], moving["clock"]
    done, planned = register_forward(con, paths, live_spec(), 36, today="2015-06-01")
    assert done["grade"] == "A" and planned["window"] == {"start": "2015-06-30", "end": "2018-06-30"}
    assert progress(con, paths, evening("2015-06-15"))[0]["phase"] == "waiting to start"

    walk(moving, "2015-06-01", "2016-12-31")
    status = progress(con, paths, evening("2017-01-10"))[0]
    assert status["phase"] == "collecting" and status["months_done"] == 18 and status["recorded"] == 19
    with pytest.raises(NotReady, match="18 of 36 months"):
        run(con, paths, done["id"], now=evening("2017-01-10"))
    assert con.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 0

    walk(moving, "2017-01-01", "2018-06-30")
    assert progress(con, paths, evening("2018-07-02"))[0]["phase"] == "ready to run"
    clock["bills_until"] = "2018-05"
    with pytest.raises(NotReady, match="Treasury bill"):
        run(con, paths, done["id"], now=evening("2018-07-02"))
    clock["until"], clock["bills_until"] = "2018-09-28", None
    run_id = run(con, paths, done["id"], now=evening("2018-09-28"))

    report = json.loads((paths.reports / run_id / "report.json").read_text())
    assert report["experiment"]["evidence_grade"] == "A"
    assert report["prospective"]["recorded_on_time"] == 36 and report["prospective"]["never_recorded"] == 0
    assert report["result"]["window"]["first_decision"] == "2015-06-30"
    assert report["result"]["window"]["whole_months_tested"] == 36
    assert report["result"]["window"]["last"] == "2018-06-29"
    assert progress(con, paths, evening("2018-10-01"))[0]["phase"] == "finished"
    clock["until"] = "2020-12-31"
    assert reproduce(con, paths, run_id)["identical"]
    again = run(con, paths, done["id"], now=evening("2020-12-31"))
    assert json.loads((paths.reports / again / "report.json").read_text())["result_sha256"] == report["result_sha256"]


def test_decisions_are_never_rewritten_and_need_no_repeat_download(moving):
    con, paths, clock = moving["con"], moving["paths"], moving["clock"]
    register_forward(con, paths, live_spec(), 36, today="2015-06-01")
    walk(moving, "2015-06-01", "2015-09-30")
    before = clock["downloads"]
    assert record_decisions(con, paths, evening("2015-10-15")) == []
    assert clock["downloads"] == before
    with pytest.raises(Exception, match="append-only"):
        con.execute("UPDATE prospective_decisions SET target = 0")


def test_late_decisions_lower_the_grade(moving):
    con, paths, clock = moving["con"], moving["paths"], moving["clock"]
    done, _ = register_forward(con, paths, live_spec(), 36, today="2015-06-01")
    walk(moving, "2015-06-01", "2017-12-31")
    clock["until"] = "2018-08-31"
    late = record_decisions(con, paths, evening("2018-08-31"))
    assert len(late) == 5 and not any(r["on_time"] for r in late)
    run(con, paths, done["id"], now=evening("2018-08-31"))
    label = latest_runs(con)[0]
    assert label["evidence_grade"] == "B" and "31 of 36" in label["grade_reason"]


def test_changed_history_is_noticed(moving):
    con, paths, clock = moving["con"], moving["paths"], moving["clock"]
    done, _ = register_forward(con, paths, live_spec(), 36, today="2015-06-01")
    walk(moving, "2015-06-01", "2018-06-30")
    revised = SESSIONS > np.datetime64("2015-06-01")
    clock["moves"][revised] = -clock["moves"][revised]
    clock["until"] = "2018-08-31"
    run(con, paths, done["id"], now=evening("2018-08-31"))
    label = latest_runs(con)[0]
    assert label["evidence_grade"] == "C" and "changed after a data revision" in label["grade_reason"]


def test_changing_the_rule_after_registration_is_noticed(moving, monkeypatch):
    from dataclasses import replace

    con, paths, clock = moving["con"], moving["paths"], moving["clock"]
    done, _ = register_forward(con, paths, live_spec(), 36, today="2015-06-01")
    walk(moving, "2015-06-01", "2018-06-30")
    clock["until"] = "2018-08-31"
    honest = registry.STRATEGIES["ma_timing"]
    edited = replace(honest, decide=lambda data, params: honest.decide(data, {**params, "lookback_months": 5}))
    monkeypatch.setitem(registry.STRATEGIES, "ma_timing", edited)
    run(con, paths, done["id"], now=evening("2018-08-31"))
    label = latest_runs(con)[0]
    assert label["evidence_grade"] == "D" and "no longer makes the decisions" in label["grade_reason"]


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"window": {"start": "2015-07-01", "end": None}}, "needs an end date"),
        ({"window": {"start": "2015-07-01", "end": "2016-07-01"}}, "at least 36 months"),
        ({"window": {"start": "2015-07-01", "end": "2018-06-30"}}, "This one has 35"),
        ({"stage": "exploratory"}, "must be registered as confirmatory"),
    ],
)
def test_weak_plans_are_refused(moving, changes, message):
    plan = {"stage": "confirmatory", "window": {"start": "2015-06-30", "end": "2018-06-30"}, **changes}
    with pytest.raises(ExperimentError, match=message):
        register(moving["con"], moving["paths"], live_spec(**plan), today="2015-06-01")


def test_a_fixed_data_source_cannot_be_used_for_the_future(seeded_lab):
    plan = spec(stage="confirmatory", sensitivity={}, window={"start": "2015-06-30", "end": "2018-06-30"})
    with pytest.raises(ExperimentError, match="never receives new data"):
        register(seeded_lab["con"], seeded_lab["paths"], plan, today="2015-06-01")
