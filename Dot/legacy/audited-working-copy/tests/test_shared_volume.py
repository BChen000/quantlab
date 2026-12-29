import json
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from conftest import batch, idea, spec
from quantlab.data import providers
from quantlab.data.market import MarketData
from quantlab.engine import session as session_engine
from quantlab.engine.orders import Fill, Liquidity, daily_tape, minute_tape, run_orders
from quantlab.engine.orders_check import run_orders_slowly
from quantlab.engine.participation import VolumeAudit, volume_limit
from quantlab.engine.session import run_sessions
from quantlab.engine.session_check import run_sessions_slowly
from quantlab.event_study import event_study
from quantlab.experiment import ExperimentError, register, reproduce, run
from quantlab.intake import submit
from quantlab.order_analysis import Desk, audit_fills, clock_control
from quantlab.stats.events import event_contrast
from quantlab.strategies import daily_rules
from quantlab.strategies.daily_rules import hurst, lag_one, level_events
from quantlab.strategies.panel_rules import past_residuals
from quantlab.strategies.registry import STRATEGIES
from test_order_engine import (  # noqa: F401
    SESSION,
    minute_lab,
    noisy_world,
    one_session,
    order_spec,
    rest,
)

DAY = 32 * 1440
LIMIT = 100.0


def bar(price, volume=1000.0, high=None, low=None):
    high, low = price if high is None else high, price if low is None else low
    return [price, high, low, price, volume]


def by_kind(out):
    return {kind: list(zip((fill.bars - DAY).tolist(), fill.quantity.tolist())) for _, kind, fill in out.fills if len(fill.bars)}


def used_per_bar(out):
    used = {}
    for *_, fill in out.fills:
        for place, amount in zip(fill.bars.tolist(), fill.quantity.tolist()):
            used[place - DAY] = used.get(place - DAY, 0.0) + amount
    return used


def test_f0031_a_stop_in_the_buying_minute_waits_for_volume_that_is_left():
    path = {**rest(102.0), 32: bar(102.0, low=98.0), 33: bar(97.0), 34: bar(96.0), **rest(96.0, 35)}
    out = one_session(path, capital=1e6)
    kinds = by_kind(out)
    assert kinds["entry"] == [(32, LIMIT)] and kinds["stop"] == [(33, LIMIT)]
    trade = out.trades[0]
    assert trade["stop_bar"] == DAY + 32 and trade["exit"] == DAY + 33 and trade["entry_cancelled_by"] == "stop"
    bought = (102.0 + 102.0 + 98.0 + 102.0) / 4
    assert trade["entry_price"] == pytest.approx(bought) and trade["received"] == pytest.approx(LIMIT * 97.0)
    assert max(used_per_bar(out).values()) <= LIMIT * (1 + 1e-12)


def test_f0031_a_partly_used_minute_leaves_the_rest_to_the_stop():
    path = {**rest(102.0), 32: bar(102.0, low=98.0), 33: bar(97.0), **rest(96.0, 34)}
    out = one_session(path, capital=70 * 101.0)
    kinds = by_kind(out)
    assert kinds["entry"] == [(32, pytest.approx(70.0))]
    assert kinds["stop"] == [(32, pytest.approx(30.0)), (33, pytest.approx(40.0))]
    worst = min(99.0, 102.0, 101.0)
    assert out.trades[0]["received"] == pytest.approx(30 * worst + 40 * 97.0)
    assert out.trades[0]["entry_cancelled_by"] is None


def test_f0031_the_rest_of_a_stop_waits_through_empty_minutes():
    path = {**rest(102.0), 32: bar(102.0, low=98.0), 33: bar(97.0, 0.0), 34: bar(97.0, 0.0), 35: bar(95.0), **rest(95.0, 36)}
    out = one_session(path, capital=50 * 101.0, volume=1000.0)
    assert by_kind(out)["stop"][0] == (32, pytest.approx(50.0))
    out = one_session(path, capital=1e6)
    assert [place for place, _ in by_kind(out)["stop"]][0] == 35


def test_f0031_no_purchase_after_the_stop():
    path = {**rest(102.0), 34: bar(100.0, low=98.0), **rest(103.0, 35)}
    out = one_session(path, capital=1e6)
    kinds = by_kind(out)
    assert [place for place, _ in kinds["entry"]] == [32, 33, 34]
    assert kinds["stop"] == [(35, LIMIT), (36, LIMIT), (37, LIMIT)]
    assert out.trades[0]["received"] / 300 == pytest.approx(103.0)


def test_stop_and_target_in_one_minute_use_the_volume_once():
    path = {**rest(102.0), 34: bar(102.0, high=120.0, low=98.0), **rest(101.0, 35)}
    out = one_session(path, capital=200 * 102.0)
    kinds = by_kind(out)
    assert "target" not in kinds and kinds["stop"] == [(34, LIMIT), (35, LIMIT)]


def test_f0032_the_target_follows_the_average_paid_so_far():
    path = {**rest(102.0), 33: bar(103.0, high=107.0, low=103.0), **rest(103.0, 34)}
    out = one_session(path, capital=1e6)
    trade = out.trades[0]
    first_goal = 102.0 + 1.5 * (102.0 - 99.0)
    assert 107.0 > first_goal
    kinds = by_kind(out)
    assert [place for place, _ in kinds["entry"]] == [32, 33] and trade["entry_cancelled_by"] == "target"
    average = (102.0 + (103.0 + 107.0 + 103.0 + 103.0) / 4) / 2
    assert trade["entry_price"] == pytest.approx(average)
    assert trade["target_price"] == pytest.approx(average + 1.5 * (average - 99.0))
    assert "target" not in kinds and trade["how"] == "session end"


def test_f0032_a_target_sells_only_what_was_held_before_the_minute():
    path = {**rest(102.0), 33: bar(103.0, 150.0, high=107.0, low=103.0), **rest(103.0, 34)}
    path[32] = bar(102.0, 80.0)
    out = one_session(path, capital=10 * 102.0 + 1.0)
    kinds = by_kind(out)
    assert kinds["entry"][0] == (32, pytest.approx(8.0)) and kinds["entry"][1][0] == 33
    second = kinds["entry"][1][1]
    assert kinds["target"] == [(33, pytest.approx(8.0))] and second < 2.1
    assert out.trades[0]["entry_cancelled_by"] is None


def test_no_target_fill_in_the_first_buying_minute():
    path = {**rest(102.0), 32: bar(102.0, high=130.0, low=102.0), **rest(102.0, 33)}
    out = one_session(path)
    assert "target" not in by_kind(out)


@pytest.mark.parametrize("changes", [
    {31: bar(98.0)},
    {32: bar(98.0)},
    {place: bar(102.0, 0.0) for place in range(32, 37)} | {37: bar(102.0, low=98.0)},
])
def test_f0032_an_order_is_cancelled_when_the_stop_is_reached_before_any_fill(changes):
    path = {**rest(98.0), 31: bar(102.0), **changes}
    if 37 in changes:
        path[31] = bar(102.0, 0.0)
    out = one_session(path)
    assert out.trades == [] and out.counts["cancelled_before_a_fill"] == 1 and out.result.equity[-1] == 1000.0


def test_f0032_nothing_is_bought_in_a_minute_that_opens_below_the_stop():
    path = {**rest(102.0), 33: bar(98.0), 34: bar(97.0), **rest(97.0, 35)}
    kinds = by_kind(one_session(path, capital=1e6))
    assert kinds["entry"] == [(32, LIMIT)] and kinds["stop"] == [(33, LIMIT)]


@pytest.mark.parametrize("seed", range(4))
def test_both_engines_agree_when_orders_crowd_into_the_same_minutes(seed):
    data, minutes = noisy_world(200 + seed, 130, depth=(0.5, 5, 50)[seed % 3])
    rng = np.random.default_rng(seed)
    met = 0
    for changes in (
        {}, {"entry": "stop_order"}, {"max_entries": 3}, {"exit": "stop_or_target", "target_multiple": 0.3},
        {"session": "new_york", "max_entries": 4, "target_multiple": 0.1, "range_minutes": 5, "entry_wait": 60},
    ):
        params = STRATEGIES["opening_range"].normalise({"session": "utc", **changes})
        rules = Liquidity(
            fee_tiers=((0, 10), (5e3, 5)), latency_bars=int(rng.integers(0, 4)), flow_bars=30,
            max_participation=float(rng.choice([0.02, 0.1, 0.5])),
        )
        tape, limit = minute_tape(data, minutes, rules), volume_limit(data, minutes, rules)
        for capital, constant in ((1e3, False), (3e5, True)):
            fast = run_sessions(data, minutes, tape, params, rules, 31, capital, constant)
            slow = run_sessions_slowly(data, minutes, tape, params, rules, 31, capital, constant)
            assert np.abs(fast.result.equity / slow - 1).max() < 1e-10
            VolumeAudit().check([r[-1] for r in fast.fills], limit)
            met += sum(t["entry_cancelled_by"] is not None for t in fast.trades)
    assert met > 50


def test_the_volume_audit_adds_up_all_orders_of_a_minute():
    data, minutes = noisy_world(41, 40)
    rules = Liquidity(max_participation=0.1, flow_bars=10)
    limit = volume_limit(data, minutes, rules)
    place = int(np.flatnonzero(limit > 0)[50])
    seen = minutes.volume[place - 10 : place].mean()
    assert limit[place] == pytest.approx(0.1 * min(seen, minutes.volume[place]))
    one = lambda share: Fill(np.array([place]), np.array([share * limit[place]]), np.ones(1), np.zeros(1))
    assert VolumeAudit().check([one(0.6), one(0.4)], limit)["bars_with_several_fills"] == 1
    with pytest.raises(RuntimeError, match="1.200 times"):
        VolumeAudit().check([one(0.6), one(0.6)], limit)
    empty = int(np.flatnonzero(minutes.volume == 0)[-1])
    with pytest.raises(RuntimeError, match="without any volume"):
        VolumeAudit().check([Fill(np.array([empty]), np.ones(1), np.ones(1), np.zeros(1))], limit)


def daily_world(rows=60, volume=1000.0):
    ones = np.ones((rows, 1))
    price = 100 * ones * np.where(np.arange(rows) % 2 == 0, 1.0, 1.01)[:, None]
    return MarketData(
        dates=np.datetime64("2020-01-01", "D") + np.arange(rows), symbols=("X",), close=price, open=price, high=price * 1.01,
        low=price * 0.99, volume=volume * ones, dividend=0 * ones, split=ones, cash_growth=np.ones(rows), calendar="24x7",
    )


def test_f0028_volume_after_the_open_cannot_change_the_fill_at_the_open():
    rules = Liquidity(fee_tiers=((0, 0),), fill_price="open", latency_bars=0, max_wait_bars=1, max_participation=0.01, trailing_days=20)
    data = daily_world()
    targets = np.full((60, 1), np.nan)
    targets[40] = 1.0
    before = run_orders(data, daily_tape(data, rules), targets, rules, 40, 1e6)
    volume = data.volume.copy()
    volume[41] = 1.0
    quiet = replace(data, volume=volume)
    after = run_orders(quiet, daily_tape(quiet, rules), targets, rules, 40, 1e6)
    assert before.fills[0][1].quantity.tolist() == [10.0] == after.fills[0][1].quantity.tolist()
    assert after.fills[1][1].quantity[0] < 10.0
    slow = run_orders_slowly(quiet, daily_tape(quiet, rules), targets, rules, 40, 1e6)
    assert np.abs(after.result.equity / slow - 1).max() < 1e-12
    VolumeAudit().check([f for _, f in after.fills], volume_limit(quiet, None, rules))


def test_f0028_the_check_for_the_future_catches_an_engine_that_uses_the_days_volume(monkeypatch):
    from quantlab import order_analysis

    rules = {
        "fee_tiers": [[0, 0]], "half_spread_bps": 1, "impact_coefficient": 0.5, "max_participation": 0.5, "latency_bars": 0,
        "max_wait_bars": 1, "trailing_days": 20, "fill_price": "open", "idle_cash": "bills", "capital_mode": "compounding",
    }
    plan = spec(liquidity=rules, execution={"fill": "next_open", "half_spread_bps": 1, "slippage_bps": 1, "initial_capital": 1000})
    data = daily_world(400)
    path = np.exp(np.cumsum(np.random.default_rng(8).normal(0, 0.03, 400)))[:, None]
    data = replace(data, **{n: getattr(data, n) * path for n in ("open", "high", "low", "close")})
    choice = STRATEGIES["fixed_mix"].normalise({"weights": [0.5], "offset_days": 0})

    def audit():
        desk = Desk(plan, data, None)
        desk.start = 30 + int(np.flatnonzero(~np.isnan(desk.targets("fixed_mix", choice)[30:, 0]))[0])
        orders = desk.trade("fixed_mix", choice, keep=True).orders
        days = [o["first_bar"] for o in orders]
        monkeypatch.setattr(order_analysis, "_audit_bars", lambda *a: days[3:9])
        return audit_fills(desk, "fixed_mix", choice, 1)

    assert audit()["passed"]
    honest = order_analysis.daily_tape
    monkeypatch.setattr(order_analysis, "daily_tape", lambda d, r: replace(honest(d, r), ceiling=d.volume[:, 0]))
    assert not audit()["passed"]


def session_spec(**changes):
    base = order_spec(
        strategy={"key": "opening_range", "params": {"session": "utc"}}, rivals=[], sensitivity={}, capacity=[1e4, 1e5]
    )
    base["liquidity"] = {**base["liquidity"], "latency_bars": 1, "capital_mode": "constant"}
    return {**base, **changes}


def test_the_look_ahead_check_catches_a_target_that_knows_the_final_average(monkeypatch):
    data, minutes = noisy_world(51, 200, depth=0.5)
    params = STRATEGIES["opening_range"].normalise({"session": "utc", "target_multiple": 0.1, "exit": "stop_or_target"})
    desk = Desk(session_spec(), data, minutes)
    desk.start = 31
    assert audit_fills(desk, "opening_range", params, 3, cuts=40)["passed"]
    honest = session_engine._open_position

    def knowing(*args):
        whole = list(args)
        multiple = whole[-1]
        whole[-1] = 1e9
        opened = honest(*whole)
        if not len(opened.bought.bars) or opened.stopped is not None:
            return honest(*args)
        average = float((opened.bought.quantity * opened.bought.price).sum() / opened.bought.total)
        return replace(opened, goal=average + multiple * (average - args[-2]), after=int(opened.bought.bars[-1]) + 1)

    monkeypatch.setattr(session_engine, "_open_position", knowing)
    assert not audit_fills(desk, "opening_range", params, 3, cuts=40)["passed"]


@pytest.mark.slow
def test_f0029_the_main_test_and_its_table_row_are_the_same_numbers(minute_lab):
    con, paths = minute_lab["con"], minute_lab["paths"]
    base = session_spec(
        rivals=[
            {"name": "Wait less", "key": "opening_range", "params": {"session": "utc", "entry": "stop_order"}},
            {"name": "Again", "key": "opening_range", "params": {"session": "utc", "entry": "stop_order"}},
        ],
        clock_control={"shifts": 19},
    )
    base["inference"] = {**base["inference"], "primary_metric": "sharpe_difference_vs_first_rival"}
    run_id = run(con, paths, register(con, paths, base, today="2018-01-01")["id"])
    result = json.loads((paths.reports / run_id / "report.json").read_text())["result"]
    tests = result["inference"]
    for name in ("low", "high", "p_value"):
        assert tests["rivals"][0][name] == tests["primary_test"][name]
    gap = tests["monthly_sharpe"]["strategy"] - tests["rivals"][0]["monthly_sharpe"]
    assert gap == pytest.approx(tests["primary_test"]["difference"], abs=1e-6)
    check = result["checks"]["one_volume_limit_per_minute"]
    assert check["passed"] and check["paths_checked"] > 10 and check["largest_share_of_limit"] <= 1 + 1e-9
    trades = pd.read_csv(paths.reports / run_id / "orders.csv")
    net = trades["received"] - trades["spent"] - trades["fees"]
    assert result["funding"]["net_result_dollars"] == pytest.approx(net.sum())
    assert result["funding"]["most_money_added_dollars"] == pytest.approx(max(-net.cumsum().min(), 0))
    control = tests["clock_control"]
    assert control["trades"] == len(trades) and control["average_net_return_bps"] == pytest.approx((net / trades["spent"]).mean() * 1e4, rel=1e-6)
    summary = result["execution"]["strategy"]
    assert summary["average_net_return_bps"] == pytest.approx(control["average_net_return_bps"])
    assert summary["average_price_move_bps"] > summary["average_net_return_bps"] + 50


def test_old_opening_range_experiments_can_only_be_replayed_by_their_own_code(minute_lab, monkeypatch):
    from quantlab import experiment

    con, paths = minute_lab["con"], minute_lab["paths"]
    old = session_spec()
    old["liquidity"] = {k: v for k, v in old["liquidity"].items() if k != "volume_budget"}
    with pytest.raises(ExperimentError, match="share one"):
        register(con, paths, old, today="2018-01-01")
    with monkeypatch.context() as patch:
        patch.setattr(experiment, "_execution_problem", lambda *a: None)
        patch.setattr(experiment, "old_fill_rules", lambda s: False)
        experiment_id = register(con, paths, old, today="2018-01-01")["id"]
        run_id = run(con, paths, experiment_id)
    with pytest.raises(ExperimentError, match="no longer used"):
        run(con, paths, experiment_id)
    done = reproduce(con, paths, run_id, with_original_code=False)
    assert done["fill_rules_replaced"] and not done["identical"] and done["matches"]


def test_f0033_the_clock_control_finds_an_edge_that_is_there_and_none_that_is_not():
    data, minutes = noisy_world(61, 160, depth=500.0)
    params = STRATEGIES["opening_range"].normalise({"session": "utc", "daily_risk": 1.0})
    free = {"fee_tiers": [[0, 0]], "half_spread_bps": 0, "impact_coefficient": 0, "latency_bars": 0}
    plan = session_spec(strategy={"key": "opening_range", "params": {"session": "utc"}})
    plan["liquidity"] = {**plan["liquidity"], **free}
    desk = Desk(plan, data, minutes)
    desk.start = 31
    nothing = clock_control(desk.trade("opening_range", params), desk, "opening_range", params, 39)
    assert nothing["p_value"] > 0.02
    lifted = {n: getattr(minutes, n).copy() for n in ("open", "high", "low", "close")}
    steps = np.zeros(minutes.size)
    for trade in desk.trade("opening_range", params).trades:
        steps[trade["signal"] + 1 : trade["signal"] + 121] += 0.0003
    path = np.exp(np.cumsum(steps))
    fine = replace(minutes, **{n: v * path for n, v in lifted.items()})
    closes = fine.close.reshape(-1, 1440)
    better = replace(
        data, open=fine.open.reshape(-1, 1440)[:, 5:6], close=closes[:, -1:],
        high=fine.high.reshape(-1, 1440).max(axis=1, keepdims=True), low=fine.low.reshape(-1, 1440).min(axis=1, keepdims=True),
    )
    desk = Desk(plan, better, fine)
    desk.start = 31
    found = clock_control(desk.trade("opening_range", params), desk, "opening_range", params, 39)
    assert found["p_value"] == pytest.approx(1 / 40) and found["average_net_return_bps"] > found["average_on_other_days_bps"] + 50


def test_event_contrast_by_hand_and_against_chance():
    rng = np.random.default_rng(7)
    outcome = rng.normal(size=2000)
    first, second = rng.random(2000) < 0.1, None
    second = ~first & (rng.random(2000) < 0.1)
    test = event_contrast(outcome, first, second, 30, 499, 1)
    assert test["difference"] == pytest.approx(outcome[first].mean() - outcome[second].mean())
    plain = np.sqrt(outcome[first].var() / first.sum() + outcome[second].var() / second.sum())
    assert test["standard_error"] == pytest.approx(plain, rel=0.25) and test["low"] < 0 < test["high"]
    strong = event_contrast(outcome + 1.0 * first, first, second, 30, 499, 1)
    assert strong["p_value"] == pytest.approx(1 / 500) and strong["low"] > 0.5
    alone = event_contrast(outcome + 1.0, first, None, 30, 499, 1)
    assert alone["difference"] == pytest.approx(outcome[first].mean() + 1.0) and alone["second_average"] is None
    false_alarms = 0
    for seed in range(120):
        noise = np.random.default_rng(1000 + seed).normal(size=600)
        smooth = np.convolve(noise, np.ones(7), "valid")
        pick = np.random.default_rng(5000 + seed).random((2, len(smooth))) < 0.12
        false_alarms += event_contrast(smooth, pick[0], pick[1] & ~pick[0], 30, 199, seed)["p_value"] <= 0.05
    assert false_alarms <= 14


def flat_levels(monkeypatch, levels=(np.log(100.0),)):
    monkeypatch.setattr(daily_rules, "density_peaks", lambda *a: tuple(levels))


def event_world(closes, highs=None, lows=None):
    close = np.array([90.0] * 31 + closes)[:, None]
    high = close.copy() if highs is None else np.array([90.0] * 31 + highs)[:, None]
    low = close.copy() if lows is None else np.array([90.0] * 31 + lows)[:, None]
    size = len(close)
    return MarketData(
        dates=np.datetime64("2020-01-01", "D") + np.arange(size), symbols=("X",), close=close, open=close.copy(), high=high,
        low=low, volume=np.ones((size, 1)), dividend=np.zeros((size, 1)), split=np.ones((size, 1)), cash_growth=np.ones(size), calendar="24x7",
    )


def test_crossings_and_failed_approaches_by_hand(monkeypatch):
    flat_levels(monkeypatch)
    closes = [95.0, 98.0, 103.0, 104.0, 102.0, 97.0, 96.0]
    highs = [96.0, 101.0, 104.0, 105.0, 104.0, 102.0, 99.0]
    lows = [94.0, 95.0, 97.0, 102.0, 99.0, 96.0, 95.0]
    data = event_world(closes, highs, lows)
    params = STRATEGIES["level_event_hold"].normalise({"event": "crossing", "lookback_days": 30, "hold_days": 2})
    crossed, failed = level_events(data, params)
    assert crossed[31:].tolist() == [0, 0, 1, 0, 0, -1, 0]
    assert failed[31:].tolist() == [0, 1, 0, 0, -1, 0, 0]
    held = STRATEGIES["level_event_hold"].decide(data, params)[31:, 0]
    assert held.tolist() == [0, 0, 1, 1, 0, 0, 0]
    other = STRATEGIES["level_event_hold"].decide(data, {**params, "event": "failed_approach"})[31:, 0]
    assert other.tolist() == [0, 1, 1, 0, 0, 0, 0]


def test_the_event_study_measures_the_days_after_the_event(monkeypatch):
    rng = np.random.default_rng(3)
    size = 900
    crossed = np.zeros(size, dtype=int)
    failed = np.zeros(size, dtype=int)
    spots = rng.permutation(np.arange(40, 860, 4))
    crossed[spots[:80]] = rng.choice([1, -1], 80)
    failed[spots[80:160]] = rng.choice([1, -1], 80)
    moves = rng.normal(0, 0.001, size)
    for place in np.flatnonzero(crossed):
        moves[place + 2] += 0.02 * crossed[place]
    level = 100 * np.exp(np.cumsum(moves))[:, None]
    data = MarketData(
        dates=np.datetime64("2015-01-01", "D") + np.arange(size), symbols=("X",), close=level, open=level, high=level, low=level,
        volume=np.ones((size, 1)), dividend=np.zeros((size, 1)), split=np.ones((size, 1)), cash_growth=np.ones(size), calendar="24x7",
    )
    monkeypatch.setattr("quantlab.event_study.level_events", lambda *a: (crossed, failed))
    plan = spec(events={"horizon_days": 1, "block_days": 60, "other_horizons": [3]}, sensitivity={"split_dates": ["2016-01-01"]})
    study = event_study(plan, data, {}, 35)
    assert study["primary"]["difference"] == pytest.approx(0.02, abs=0.001) and study["primary"]["low"] > 0.015
    assert study["primary"]["first_events"] == 80 and study["other_horizons"][0]["difference"] == pytest.approx(0.02, abs=0.003)
    assert sum(p["first_events"] for p in study["periods"]) == 80
    assert study["adjusted_for_likeness"]["difference"] == pytest.approx(0.02, abs=0.002)
    assert {d["direction"] for d in study["directions"]} == {"both directions", "from below", "from above"}


def test_persistence_measures_are_centred_on_noise_and_see_trends():
    rng = np.random.default_rng(11)
    noise = np.array([[hurst(x), lag_one(x)] for x in rng.normal(size=(1500, 256))])
    assert noise.mean(axis=0) == pytest.approx([0.5, 0.0], abs=0.012)
    sticky = []
    for _ in range(200):
        x, out = 0.0, np.empty(256)
        for k in range(256):
            x = 0.6 * x + rng.normal()
            out[k] = x
        sticky.append([hurst(out), lag_one(out)])
    assert np.mean(sticky, axis=0)[0] > 0.6 and np.mean(sticky, axis=0)[1] > 0.5


def test_the_rescaled_range_by_hand():
    values = np.random.default_rng(2).normal(size=64)
    logs, gaps = [], []
    for size in (8, 16, 32):
        ratios = []
        for block in range(64 // size):
            part = values[block * size : (block + 1) * size]
            path = [0.0]
            for value in part:
                path.append(path[-1] + value - part.mean())
            ratios.append((max(path) - min(path)) / np.sqrt(((part - part.mean()) ** 2).mean()))
        from math import gamma, pi, sqrt

        expected = gamma((size - 1) / 2) / (sqrt(pi) * gamma(size / 2)) * sum(sqrt((size - i) / i) for i in range(1, size))
        logs.append(np.log(size))
        gaps.append(np.log(np.mean(ratios)) - np.log(expected))
    slope = ((np.array(logs) - np.mean(logs)) * np.array(gaps)).sum() / ((np.array(logs) - np.mean(logs)) ** 2).sum()
    assert hurst(values) == pytest.approx(0.5 + slope)


def test_the_switch_follows_or_fades_the_last_month(monkeypatch):
    data = daily_world(400)
    drift = np.exp(np.cumsum(np.where((np.arange(400) // 30) % 2 == 0, 0.001, -0.001)))[:, None]
    data = replace(data, close=100 * drift)
    rule = STRATEGIES["persistence_switch"]
    follow = rule.decide(data, rule.normalise({"filter": "always_momentum", "window_days": 64}))[:, 0]
    fade = rule.decide(data, rule.normalise({"filter": "always_reversal", "window_days": 64}))[:, 0]
    seen = ~np.isnan(follow)
    assert (follow[seen] + fade[seen] == 1).all() and 0 < follow[seen].mean() < 1
    monkeypatch.setattr(daily_rules, "hurst", lambda x: 0.7)
    assert np.array_equal(rule.decide(data, rule.normalise({"filter": "hurst", "window_days": 64}))[:, 0], follow, equal_nan=True)
    monkeypatch.setattr(daily_rules, "hurst", lambda x: 0.3)
    assert np.array_equal(rule.decide(data, rule.normalise({"filter": "hurst", "window_days": 64}))[:, 0], fade, equal_nan=True)


def panel(rows=200, count=6, seed=4):
    rng = np.random.default_rng(seed)
    market = rng.normal(0.006, 0.04, rows)
    returns = market[:, None] * rng.uniform(0.6, 1.4, count) + rng.normal(0, 0.02, (rows, count))
    months = pd.period_range("1990-01", periods=rows, freq="M")
    frame = pd.DataFrame({"date": months.to_timestamp(how="end").normalize().to_numpy().astype("datetime64[s]")})
    for k in range(count):
        frame[f"A{k}"] = returns[:, k]
    frame["bill"] = 0.002
    return frame, returns


def panel_market(frame):
    names = [c for c in frame if c.startswith("A")]
    growth = np.vstack((np.ones(len(names)), np.cumprod(1 + frame[names].to_numpy(), axis=0)))
    dates = np.concatenate(([np.datetime64("1989-12-31")], frame["date"].to_numpy().astype("datetime64[D]")))
    return MarketData(
        dates=dates, symbols=tuple(names), close=growth, dividend=np.zeros(growth.shape), split=np.ones(growth.shape),
        cash_growth=np.concatenate(([1.0], 1 + frame["bill"].to_numpy())), calendar="monthly",
    )


def test_residuals_leave_nothing_of_the_removed_components():
    _, returns = panel()
    window = returns[:60]
    left = past_residuals(window, 2)
    scaled = (window - window.mean(axis=0)) / window.std(axis=0, ddof=1)
    values, vectors = np.linalg.eigh(np.corrcoef(window.T))
    assert np.abs(left @ vectors[:, -2:]).max() < 1e-10
    assert (left**2).sum() == pytest.approx(59 * values[:-2].sum())
    assert past_residuals(window, 0) == pytest.approx(scaled)


def test_plain_momentum_picks_the_winners_of_the_months_before_last():
    frame, returns = panel()
    data = panel_market(frame)
    rule = STRATEGIES["residual_momentum"]
    params = rule.normalise({"score": "plain", "window_months": 24, "picks": 2, "components": 1})
    targets = rule.decide(data, params)
    assert np.isnan(targets[23]).all() and not np.isnan(targets[24]).any()
    worst = rule.decide(data, {**params, "direction": "reversal"})
    scaled = rule.decide(data, {**params, "score": "scaled"})
    for row in range(24, 200, 3):
        months = np.log1p(returns[row - 12 : row - 1])
        past = months.sum(axis=0)
        assert set(np.flatnonzero(targets[row])) == set(np.argsort(-past)[:2]) and targets[row].sum() == pytest.approx(1.0)
        assert set(np.flatnonzero(worst[row])) == set(np.argsort(past)[:2])
        assert set(np.flatnonzero(scaled[row])) == set(np.argsort(-past / months.std(axis=0, ddof=1))[:2])
    residual = {**params, "score": "residual"}
    whole = rule.decide(data, residual)
    assert np.array_equal(rule.decide(data.head(120), residual), whole[:120], equal_nan=True)


def test_a_panel_experiment_runs_on_the_reference_track(lab, monkeypatch):
    con, paths = lab["con"], lab["paths"]
    frame, _ = panel(180)
    item = providers.Fetched(frame, "monthly_panel", "monthly", "https://example.test/p", b"p", {"calendar": "monthly"})
    monkeypatch.setitem(providers.PROVIDERS, "industries_pinned", lambda s: item)
    submit(con, batch(idea(universe={"kind": "single_instrument", "symbols": ["US12"]})))
    plan = spec(
        strategy={"key": "residual_momentum", "params": {"window_months": 36, "components": 1, "picks": 2}},
        data={
            "market": "us_equities", "asset": {"provider": "industries_pinned", "symbol": "US12"},
            "cash": {"provider": "industries_pinned", "symbol": "US12"},
        },
        execution={"fill": "same_close", "half_spread_bps": 5, "slippage_bps": 5},
        rivals=[{"name": "Plain momentum", "key": "residual_momentum", "params": {"score": "plain", "window_months": 36, "components": 1, "picks": 2}}],
        sensitivity={"cost_bps": [0, 25], "rule_params": {"components": [1, 2]}},
    )
    plan["inference"] = {**plan["inference"], "primary_metric": "sharpe_difference_vs_first_rival"}
    entry = register(con, paths, plan, today="2015-01-01")
    assert entry["track"] == "reference"
    run_id = run(con, paths, entry["id"])
    result = json.loads((paths.reports / run_id / "report.json").read_text())["result"]
    tests = result["inference"]
    assert tests["primary_benchmark"] == "Plain momentum" and tests["rivals"][0]["p_value"] == tests["primary_test"]["p_value"]
    assert tests["monthly_sharpe"]["strategy"] - tests["rivals"][0]["monthly_sharpe"] == pytest.approx(tests["primary_test"]["difference"])
    chosen = pd.read_csv(paths.reports / run_id / "decisions.csv")
    assert (chosen.groupby("decision_date")["target_weight"].sum().round(9) == 1).all() and chosen["asset"].str.startswith("A").all()
    assert reproduce(con, paths, run_id)["identical"]


@pytest.mark.slow
def test_an_event_experiment_names_what_it_compares(minute_lab):
    con, paths = minute_lab["con"], minute_lab["paths"]
    params = {"event": "crossing", "lookback_days": 60, "prominence": 0.05, "hold_days": 5}
    plan = order_spec(
        strategy={"key": "level_event_hold", "params": params},
        rivals=[{"name": "Failed approaches", "key": "level_event_hold", "params": {**params, "event": "failed_approach"}}],
        sensitivity={"split_dates": ["2015-01-01"]}, capacity=[1e4, 1e5],
        events={"horizon_days": 5, "block_days": 60, "other_horizons": [1], "other_blocks": [30]},
    )
    with pytest.raises(ExperimentError, match="belong together"):
        register(con, paths, plan, today="2018-01-01")
    plan["inference"] = {**plan["inference"], "primary_metric": "event_return_difference"}
    run_id = run(con, paths, register(con, paths, plan, today="2018-01-01")["id"])
    result = json.loads((paths.reports / run_id / "report.json").read_text())["result"]
    assert result["inference"]["primary_unit"] == "return" and "5 days" in result["verdict"]["text"]
    assert result["inference"]["primary_test"]["first_events"] > 10
    assert reproduce(con, paths, run_id)["identical"]


def test_the_clock_control_starts_from_the_runs_own_trades_when_first_orders_fail():
    data, minutes = noisy_world(71, 200, depth=0.5)
    params = STRATEGIES["opening_range"].normalise({"session": "utc", "range_minutes": 5})
    plan = session_spec(strategy={"key": "opening_range", "params": {"session": "utc", "range_minutes": 5}})
    plan["liquidity"] = {**plan["liquidity"], "latency_bars": 20}
    desk = Desk(plan, data, minutes)
    desk.start = 31
    whole = desk.trade("opening_range", params)
    assert whole.counts["cancelled_before_a_fill"] + whole.counts["unfilled"] > 0
    top = {t["session_open"]: t["range_high"] for t in whole.trades}
    later = 0
    for trade in whole.trades:
        span = slice(trade["session_open"] + 5, trade["signal"])
        fired = (minutes.close[span] > top[trade["session_open"]]) & (minutes.open[span] <= top[trade["session_open"]])
        later += bool((fired & (minutes.volume[span] > 0)).any())
    assert later > 0
    control = clock_control(whole, desk, "opening_range", params, 9)
    net = [(t["received"] - t["spent"] - t["fees"]) / t["spent"] for t in whole.trades if t["closed"]]
    assert control["trades"] == len(whole.trades) and control["average_net_return_bps"] == pytest.approx(np.mean(net) * 1e4)


def test_an_event_result_is_never_called_a_profit():
    from quantlab.accounting import conclusion

    say = lambda verdict, survives, cagr: conclusion("executable", "exploratory", "C", verdict, survives, cagr, True)
    assert say("supported", False, -0.1) == (
        "A price pattern, but it could be luck given all the ideas tried. Trading it lost money"
    )
    assert say("supported", True, 0.1) == "Price pattern on old data, needs a forward test"
    assert say("inconclusive", False, -0.1) == "No proven pattern. Trading it lost money"
    assert conclusion("executable", "exploratory", "C", "supported", False, -0.1) == "Lost money, but less than its benchmark"
