from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from quantlab.engine.orders import Fill, Liquidity, buy, minute_exposure, minute_tape, sell
from quantlab.engine.session import Book, SessionRun
from quantlab.order_analysis import Desk, _closed_returns, _shift_outcome, average_exposure, exposure_matched
from test_order_engine import FREE, flat_day, order_spec, tape_of, world


def events(bars, quantity, marks, fee=0):
    bars, quantity, marks = np.array(bars), np.array(quantity), np.array(marks)
    return bars, quantity, -quantity * marks - np.abs(quantity) * marks * fee


def test_partial_fill_minute_start_weights_and_residual_inventory():
    fills = [events([0, 1, 2, 4], [2, 3, -1, -4], [10] * 4)]
    exposure, cash, held = minute_exposure(np.full(5, 10.0), 0, 100.0, 0.0, fills)
    assert exposure == pytest.approx(np.mean([0, .2, .5, .4, .4])) == pytest.approx(.3)
    assert cash == pytest.approx(100) and held == pytest.approx(0)
    delayed = [events([0, 1, 2], [2, 3, -1], [10] * 3)]
    mean, cash, held = minute_exposure(np.full(5, 10.0), 0, 100.0, 0.0, delayed)
    assert mean == pytest.approx(.3) and held == pytest.approx(4) and cash == pytest.approx(60)
    # Independent calculation from chronological events, including a same-minute
    # buy and sell. Mark exposure before fills and retain the executed P&L.
    prices = [10, 11, 9, 10, 12]
    events_by_bar = {0: [(2, 10)], 1: [(3, 11), (-1, 11)], 3: [(-2, 10)]}
    money, quantity, independent_weights = 100., 0., []
    independent_events = []
    for t, mark in enumerate(prices):
        independent_weights.append(quantity * mark / (money + quantity * mark))
        for amount, fill_price in events_by_bar.get(t, []):
            quantity += amount
            money -= amount * fill_price + abs(amount * fill_price) * .01
            independent_events.append(events([t], [amount], [fill_price], .01))
    mean, cash, held = minute_exposure(np.array(prices), 0, 100.0, 0.0, independent_events)
    assert mean == pytest.approx(np.mean(independent_weights))
    assert cash == pytest.approx(money) and held == pytest.approx(quantity)


def test_inventory_gap_and_opening_weight_gross_return():
    # 20% of opening NAV invested; asset appreciates 10% without fills.
    exposure, cash, held = minute_exposure(np.array([10.0]), 0, 80, 2, [])
    assert exposure == pytest.approx(.2)
    assert (cash + held * 11) / (cash + held * 10) - 1 == pytest.approx(.02)
    # A carried mark can value inventory but cannot itself be a fill.
    tape = replace(tape_of([10, 10, 10, 10], [0, 0, 3, 0]), open_mark=np.full(4, 10.0))
    rules = Liquidity(max_participation=None, latency_bars=0, fee_tiers=((0, 0),), **FREE)
    assert buy(tape, 0, 4, 50., 0., 0., rules, 0.).bars.tolist() == [2]
    assert sell(tape, 0, 4, 5., 0., 0., rules).bars.tolist() == [2]
    assert len(buy(tape, 0, 2, 50., 0., 0., rules, 0.).bars) == 0
    assert len(sell(tape, 0, 2, 5., 0., 0., rules).bars) == 0
    missing = tape_of([np.nan, 0, 10], [100, 100, 100])
    for capped in (rules, replace(rules, max_participation=.1)):
        assert buy(missing, 0, 3, 50., 0., 0., capped, 0.).bars.tolist() == [2]
        assert sell(missing, 0, 3, 5., 0., 0., capped).bars.tolist() == [2]


def test_session_book_replays_actual_amounts_not_final_quantity():
    data, minutes = world([flat_day(10.) for _ in range(35)])
    rules = Liquidity(fee_tiers=((0, 0),), **FREE)
    tape = minute_tape(data, minutes, rules)
    book = Book(data, tape, 31, 100., False)
    start = 32 * 1440
    entry = Fill(np.array([start, start + 1]), np.array([2., 3.]), np.array([10., 10.]), np.zeros(2))
    exit = Fill(np.array([start + 2, start + 4]), np.array([1., 4.]), np.array([10., 10.]), np.zeros(2))
    book.book(1, entry, 0., 0.)
    book.book(-1, exit, 0., 0.)
    book.settle(33)
    assert book.exposed[1] == pytest.approx(1.5 / 1440)
    assert book.marked[1] == 0.
    assert book.equity[1] == pytest.approx(100.)


def test_comparator_rebuilds_own_costs_and_matches_realized_weight():
    data, minutes = world([flat_day(10.) for _ in range(40)])
    plan = order_spec()
    plan["execution"]["initial_capital"] = 1000
    plan["liquidity"] = {**plan["liquidity"], "impact_coefficient": 0., "half_spread_bps": 0., "fee_tiers": [[0, 40]],
                         "minimum_order": 0., "rebalance_band": 0., "max_participation": None, "latency_bars": 5}
    desk = Desk(plan, data, minutes)
    desk.start = 31
    strategy = desk.hold(weight=.2).result
    matched, info = exposure_matched(desk, strategy)
    assert info["kind"].startswith("full-sample descriptive")
    assert info["matched_within_tolerance"] and abs(info["match_error"]) <= 1e-4
    assert average_exposure(matched) == pytest.approx(average_exposure(strategy), abs=1e-4)
    assert matched.costs.sum() > 0 and matched.traded.sum() > 0
    assert np.array_equal(matched.dates, strategy.dates)
    assert matched.equity[-1] < matched.equity[0]


def test_shift_denominators_use_completed_positions_and_preserve_attempts():
    values = SimpleNamespace(dates=np.arange(3))
    run = SessionRun(values, trades=[
        {"session_open": 100, "spent": 10., "received": 11., "fees": .1, "closed": True},
        {"session_open": 200, "spent": 10., "received": 0., "fees": .1, "closed": False},
    ], session_outcomes=[
        {"session_open": 100, "eligible": True, "attempts": 2, "entered": 1, "completed": 1, "residual_quantity": 0., "reasons": ["unfilled"]},
        {"session_open": 200, "eligible": True, "attempts": 1, "entered": 1, "completed": 0, "residual_quantity": 1., "reasons": ["residual_inventory"]},
        {"session_open": 300, "eligible": True, "attempts": 1, "entered": 0, "completed": 0, "residual_quantity": 0., "reasons": ["unfilled"]},
    ])
    place = {100: 0, 200: 1, 300: 2}
    outcome = _shift_outcome(run, place, np.array([1, 1, 1]), 0)
    assert outcome["entry_attempts"] == 4
    assert outcome["positions_entered"] == 2
    assert outcome["completed_trades"] == 1
    assert outcome["completed_sessions"] == [0]
    assert outcome["missed_scheduled_sessions"] == [2]
    assert outcome["residual_inventory"] == [{"session": 1, "quantity": 1.}]
    assert outcome["reasons"]["unfilled"] == [0, 2]
    assert _closed_returns(run, place) == {0: pytest.approx(.09)}
