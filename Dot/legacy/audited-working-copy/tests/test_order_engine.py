import gzip
import json
import math
from dataclasses import replace
from datetime import date

import numpy as np
import pandas as pd
import pytest

from conftest import batch, bills_frame, idea, random_market, spec
from quantlab.accounting import flag_run, conclusion, idea_report, latest_runs, near_copies, overlap_notes, run_label
from quantlab.analysis import size_check
from quantlab.data import providers
from quantlab.data.market import MarketData
from quantlab.data.minutes import MinuteData
from quantlab.data.providers import DataError, parse_bitstamp, parse_bitstamp_minutes
from quantlab.data.quality import check_minutes
from quantlab.engine import Execution, run_vector
from quantlab.engine.orders import Liquidity, Tape, buy, daily_tape, minute_tape, run_orders, sell
from quantlab.engine.orders_check import run_orders_slowly
from quantlab.engine.session import run_sessions, session_table
from quantlab.engine.session_check import run_sessions_slowly
from quantlab.experiment import ExperimentError, after_size_check, register, reproduce, run
from quantlab.intake import submit
from quantlab.stats.regimes import regime_table
from quantlab.stats.trades import equity_without, trade_dependence
from quantlab.strategies.registry import STRATEGIES

FREE = dict(half_spread_bps=0, impact_coefficient=0, minimum_order=0, rebalance_band=0)
FIRST_DAY = 17_000


def tape_of(price, volume, recent=None) -> Tape:
    price, volume = np.array(price, dtype=float), np.array(volume, dtype=float)
    seen = volume if recent is None else np.array(recent, dtype=float)
    return Tape(np.array([0, len(price)]), price, volume, seen, np.array([volume.sum()]), np.array([0.02]), np.array([100.0]))


def flat_day(price=100.0, volume=10.0):
    rows = [[price, price, price, price, volume] for _ in range(1440)]
    return np.array(rows)


def world(days: list[np.ndarray], idle=None) -> tuple[MarketData, MinuteData]:
    table = np.vstack(days)
    minutes = MinuteData(FIRST_DAY * 1440, *(table[:, k].astype(float) for k in range(5)))
    size = len(days)
    dates = (np.arange(size) + FIRST_DAY).astype("datetime64[D]")
    pick = lambda f, k: np.array([f(d[:, k]) for d in days], dtype=float)[:, None]
    data = MarketData(
        dates=dates, symbols=("BTCUSD",), open=np.array([d[5, 0] for d in days])[:, None],
        close=np.array([d[-1, 3] for d in days])[:, None], high=pick(np.max, 1), low=pick(np.min, 2),
        volume=pick(np.sum, 4), dividend=np.zeros((size, 1)), split=np.ones((size, 1)),
        cash_growth=np.ones(size), calendar="24x7", idle_growth=idle,
    )
    return data, minutes


def noisy_world(seed: int, days: int, depth: float = 5.0) -> tuple[MarketData, MinuteData]:
    rng = np.random.default_rng(seed)
    count = days * 1440
    empty = rng.random(count) < 0.2
    moves = np.where(empty, 0.0, rng.normal(0, 0.0012, count))
    close = 100 * np.exp(np.cumsum(moves))
    opens = np.concatenate(([100.0], close[:-1]))
    up = np.where(empty, 0.0, rng.uniform(0, 0.001, count))
    down = np.where(empty, 0.0, rng.uniform(0, 0.001, count))
    table = np.column_stack(
        (opens, np.maximum(opens, close) * (1 + up), np.minimum(opens, close) * (1 - down), close,
         np.where(empty, 0.0, np.round(rng.exponential(depth, count), 8) + 1e-8))
    )
    data, minutes = world([table[d * 1440 : (d + 1) * 1440] for d in range(days)])
    growth = np.concatenate(([1.0], np.exp(rng.uniform(0, 2e-4, days - 1))))
    return replace(data, cash_growth=growth), minutes


def test_an_order_skips_empty_minutes_and_can_stay_partly_filled():
    rules = Liquidity(max_participation=0.1, latency_bars=0, max_wait_bars=5, **FREE)
    tape = tape_of([10, 11, 12, 13], [50, 0, 30, 20], recent=[100, 100, 100, 100])
    fill = sell(tape, 0, 4, 100.0, 0.0, 0.0, rules)
    assert fill.bars.tolist() == [0, 2, 3]
    assert fill.quantity.tolist() == [5.0, 3.0, 2.0]
    assert fill.price.tolist() == [10, 12, 13] and fill.total == 10.0


def test_an_order_is_sized_from_volume_seen_before_the_minute():
    rules = Liquidity(max_participation=0.1, latency_bars=0, **FREE)
    tape = tape_of([10, 10, 10], [1000, 1000, 1000], recent=[0, 20, 5000])
    fill = sell(tape, 0, 3, 1e9, 0.0, 0.0, rules)
    assert fill.quantity.tolist() == [2.0, 100.0]


def test_market_impact_follows_the_square_root_law_however_the_order_is_split():
    rules = Liquidity(max_participation=1.0, latency_bars=0, half_spread_bps=0, impact_coefficient=0.9)
    scale = 2 / 3 * 0.9 * 0.04 / math.sqrt(400.0)
    whole = sell(tape_of([100.0], [25.0]), 0, 1, 25.0, 0.0, scale, rules)
    pieces = sell(tape_of([100.0] * 5, [5.0] * 5), 0, 5, 25.0, 0.0, scale, rules)
    average = 2 / 3 * 0.9 * 0.04 * math.sqrt(25 / 400)
    assert whole.price[0] == pytest.approx(100 * (1 - average), rel=1e-12)
    assert (pieces.quantity * pieces.price).sum() / 25 == pytest.approx(100 * (1 - average), rel=1e-12)
    assert np.all(np.diff(pieces.price) < 0)


def test_a_purchase_spends_exactly_its_budget_including_every_cost():
    rules = Liquidity(max_participation=0.5, latency_bars=0, half_spread_bps=10, impact_coefficient=1.0)
    scale = 0.003
    fill = buy(tape_of([100, 101, 99, 100], [4, 4, 4, 4]), 0, 4, 500.0, 0.0, scale, rules, 0.004)
    done, paid = 0.0, 0.0
    for quantity, base in zip(fill.quantity, (100, 101, 99, 100)):
        impact = scale * ((done + quantity) ** 1.5 - done**1.5)
        paid += base * (quantity * 1.001 + impact) * 1.004
        done += quantity
    assert paid == pytest.approx(500.0, rel=1e-12) and fill.quantity[0] == 2.0 and 0 < fill.quantity[-1] < 2.0


def test_fees_fall_with_the_accounts_own_volume():
    rules = Liquidity(fee_tiers=((0, 40), (10_000, 30), (100_000, 20)))
    assert [rules.fee(v) for v in (0, 9_999, 10_000, 99_999, 1e9)] == [0.004, 0.004, 0.003, 0.003, 0.002]
    with pytest.raises(ValueError):
        Liquidity(fee_tiers=((5, 40),))


def one_buy(days, rules, capital=1000.0, idle=None, constant=False):
    data, minutes = world(days, idle)
    targets = np.full((data.rows, 1), np.nan)
    targets[31] = 1.0
    return data, run_orders(data, minute_tape(data, minutes, rules), targets, rules, 31, capital, constant)


def test_delay_waiting_time_and_leftovers():
    days = [flat_day() for _ in range(35)]
    days[32] = flat_day(volume=0.0)
    days[32][100:103] = [100, 100, 100, 100, 10.0]
    rules = Liquidity(max_participation=0.1, latency_bars=5, max_wait_bars=102, flow_bars=1440, **FREE)
    _, out = one_buy(days, rules)
    first, second = out.orders[0], out.orders[1]
    seen = 1340 * 10 / 1440
    assert (first["first_fill"], first["last_fill"]) == (32 * 1440 + 100, 32 * 1440 + 101)
    assert first["quantity"] == pytest.approx(2 * 0.1 * seen)
    assert first["complete"] is False and second["continues"] is True
    assert second["first_fill"] == 33 * 1440 + 5 and second["quantity_before"] == pytest.approx(first["quantity"])
    assert out.result.weights[-1, 0] == pytest.approx(1.0) and out.result.equity[-1] == pytest.approx(1000 / 1.004)


def test_idle_cash_can_earn_nothing_while_the_yardstick_still_does():
    days = [flat_day() for _ in range(40)]
    data, minutes = world(days)
    growth = np.concatenate(([1.0], np.full(39, 1.001)))
    data = replace(data, cash_growth=growth, idle_growth=np.ones(40))
    targets = np.full((40, 1), np.nan)
    targets[31] = 0.0
    rules = Liquidity(max_participation=0.1, **FREE)
    out = run_orders(data, minute_tape(data, minutes, rules), targets, rules, 31, 500.0).result
    assert (out.equity == 500.0).all() and out.excess_returns[0] == pytest.approx(-0.001)
    vector = run_vector(data, targets, Execution(), 31)
    assert vector.equity[-1] == vector.equity[0] and vector.cash_growth[1] == 1.001


@pytest.mark.parametrize("capital", [1e3, 1e6])
@pytest.mark.parametrize("constant", [False, True])
@pytest.mark.parametrize("partial", [False, True])
def test_two_order_engines_agree(capital, constant, partial):
    data, minutes = noisy_world(3, 90)
    rng = np.random.default_rng(4)
    choice = rng.random((90, 1)) if partial else (rng.random((90, 1)) < 0.5).astype(float)
    choice[40:45] = np.nan
    rules = Liquidity(fee_tiers=((0, 40), (5e3, 30), (5e4, 20)), latency_bars=3, max_wait_bars=400, flow_bars=30)
    tape = minute_tape(data, minutes, rules)
    fast = run_orders(data, tape, choice, rules, 35, capital, constant)
    slow = run_orders_slowly(data, tape, choice, rules, 35, capital, constant)
    assert np.abs(fast.result.equity / slow - 1).max() < 1e-10
    if capital == 1e6:
        assert not all(o["complete"] for o in fast.orders)


def test_daily_bars_with_dividends_and_splits_agree_in_both_engines():
    data = random_market(6, last=date(2001, 12, 31))
    data = replace(data, high=np.maximum(data.open, data.close), low=np.minimum(data.open, data.close))
    targets = STRATEGIES["down_streak"].decide(data, {"length": 1})
    rules = Liquidity(fee_tiers=((0, 0),), latency_bars=0, max_wait_bars=1, fill_price="open", max_participation=0.01, trailing_days=20)
    tape = daily_tape(data, rules)
    for capital in (1e5, 1e9):
        fast = run_orders(data, tape, targets, rules, 40, capital)
        assert np.abs(fast.result.equity / run_orders_slowly(data, tape, targets, rules, 40, capital) - 1).max() < 1e-10


def test_a_dividend_or_a_split_is_not_volatility():
    size = 40
    flat = np.full((size, 1), 100.0)
    rate = np.where(np.arange(size) % 2 == 0, 1.0, 1.01)[:, None]
    plain = MarketData(
        dates=np.datetime64("2020-01-01", "D") + np.arange(size), symbols=("X",), close=flat * rate, open=flat * rate,
        dividend=np.zeros((size, 1)), split=np.ones((size, 1)), cash_growth=np.ones(size), calendar="24x7",
        volume=np.full((size, 1), 1e6),
    )
    close, volume = plain.close.copy(), plain.volume.copy()
    dividend, split = plain.dividend.copy(), plain.split.copy()
    split[25], close[25:], volume[25:] = 2.0, close[25:] / 2, volume[25:] * 2
    dividend[30] = 5.0
    close[30:] *= (close[30] - 5.0) / close[30]
    changed = replace(plain, close=close, open=close, volume=volume, dividend=dividend, split=split)
    rules = Liquidity(fill_price="open", latency_bars=0, max_wait_bars=1, trailing_days=20)
    before, after = daily_tape(plain, rules), daily_tape(changed, rules)
    assert after.volatility[24] == pytest.approx(before.volatility[24])
    assert after.volatility[39] == pytest.approx(before.volatility[39], rel=1e-9)
    assert after.average_volume[39] == pytest.approx(2 * before.average_volume[39])


def test_without_limits_the_order_engine_equals_the_old_engine():
    data, minutes = noisy_world(8, 120)
    targets = np.full((120, 1), np.nan)
    targets[31:] = (np.random.default_rng(9).random((89, 1)) < 0.5).astype(float)
    rules = Liquidity(fee_tiers=((0, 45),), max_participation=None, latency_bars=5, fill_price="open", **FREE)
    new = run_orders(data, minute_tape(data, minutes, rules), targets, rules, 31, 1e5).result
    old = run_vector(data, targets, Execution(half_spread_bps=40, slippage_bps=5), 31)
    assert np.abs(new.equity / old.equity - 1).max() < 1e-12
    assert len(new.trips) == len(old.trips)
    for a, b in zip(new.trips, old.trips):
        assert (a["entry"], a["exit"]) == (b["entry"], b["exit"]) and a["after"] / a["before"] == pytest.approx(b["after"] / b["before"])


def breakout_day(after: dict[int, list[float]], volume=1000.0):
    day = flat_day(100.0, volume)
    day[0:15, 1], day[0:15, 2] = 101.0, 99.0
    for bar, row in after.items():
        day[bar] = row
    return day


SESSION = STRATEGIES["opening_range"].normalise({"session": "utc", "daily_risk": 1.0})
SIGNAL = {30: [100.0, 101.5, 100.0, 101.5, 1000.0]}


def one_session(after, params=SESSION, capital=1000.0, volume=1000.0, **changes):
    days = [flat_day() for _ in range(32)] + [breakout_day({**SIGNAL, **after}, volume)] + [flat_day()]
    data, minutes = world(days)
    rules = Liquidity(fee_tiers=((0, 0),), latency_bars=1, max_participation=0.1, flow_bars=5, **{**FREE, **changes})
    tape = minute_tape(data, minutes, rules)
    out = run_sessions(data, minutes, tape, params, rules, 31, capital)
    slow = run_sessions_slowly(data, minutes, tape, params, rules, 31, capital)
    assert np.abs(out.result.equity / slow - 1).max() < 1e-12
    return out


def rest(price, first=31, last=1440):
    return {bar: [price, price, price, price, 1000.0] for bar in range(first, last)}


def test_signal_delay_and_target():
    path = {**rest(102.0), 50: [102.0, 106.6, 102.0, 106.0, 1000.0]}
    out = one_session(path)
    trade = out.trades[0]
    day = 32 * 1440
    assert (trade["signal"], trade["first_fill"], trade["exit"], trade["how"]) == (day + 30, day + 32, day + 50, "target")
    assert trade["entry_price"] == 102.0 and trade["target_price"] == pytest.approx(102 + 1.5 * (102 - 99))
    assert out.result.equity[-1] == pytest.approx(1000 / 102 * 106.5)


def test_a_minute_that_touches_stop_and_target_counts_as_a_stop():
    path = {**rest(102.0), 50: [102.0, 110.0, 98.0, 102.0, 1000.0], **rest(103.0, 51)}
    trade = one_session(path).trades[0]
    assert trade["how"] == "stop"
    worst = min(99.0, 102.0, (102 + 110 + 98 + 102) / 4)
    assert trade["received"] / trade["quantity"] == pytest.approx(worst)


def test_a_gap_through_the_stop_fills_at_the_worse_price():
    path = {**rest(102.0), **rest(90.0, 50)}
    trade = one_session(path).trades[0]
    assert trade["how"] == "stop" and trade["received"] / trade["quantity"] == pytest.approx(90.0)


def test_a_touch_of_the_target_is_not_a_fill():
    path = {**rest(102.0), 50: [102.0, 106.5, 102.0, 102.0, 1000.0]}
    trade = one_session(path).trades[0]
    assert trade["how"] == "session end" and trade["exit"] == 32 * 1440 + 1435


def test_a_target_can_fill_in_parts_and_the_rest_meets_the_stop():
    path = {**rest(102.0), 50: [102.0, 107.0, 102.0, 102.0, 20.0], 60: [102.0, 102.0, 98.0, 98.0, 1000.0], **rest(98.0, 61)}
    out = one_session(path)
    kinds = {kind: fill.total for _, kind, fill in out.fills}
    assert kinds["target"] == pytest.approx(2.0) and kinds["stop"] == pytest.approx(1000 / 102 - 2.0)
    assert out.trades[0]["how"] == "stop"


def test_empty_minutes_after_the_signal_delay_the_entry_and_a_late_order_is_dropped():
    quiet = {bar: [102.0, 102.0, 102.0, 102.0, 0.0] for bar in range(31, 40)}
    out = one_session({**rest(102.0), **quiet})
    assert out.trades[0]["first_fill"] == 32 * 1440 + 41
    silent = {bar: [102.0, 102.0, 102.0, 102.0, 0.0] for bar in range(31, 1440)}
    out = one_session(silent)
    assert out.trades == [] and out.counts["unfilled"] == 1 and out.result.equity[-1] == 1000.0


def test_no_entry_after_noon_and_no_entry_without_a_fresh_crossing():
    late = {30: [100.0] * 4 + [1000.0], 719: [100.0, 101.5, 100.0, 101.5, 1000.0], **rest(101.5, 720)}
    assert one_session(late).trades == []
    already = {30: [101.2, 101.5, 101.2, 101.5, 1000.0], **rest(101.5)}
    assert one_session(already).trades == []


def test_a_resting_stop_order_buys_at_the_stop_or_worse():
    params = {**SESSION, "entry": "stop_order"}
    trade = one_session(rest(101.5), params).trades[0]
    assert trade["first_fill"] == trade["signal"] == 32 * 1440 + 30
    assert trade["entry_price"] == pytest.approx(max(101.01, 100.0, (100 + 101.5 + 100 + 101.5) / 4))


def test_position_size_respects_the_risk_budget():
    params = {**SESSION, "daily_risk": 0.005}
    trade = one_session(rest(102.0), params).trades[0]
    assert trade["spent"] == pytest.approx(1000 * 0.005 / ((101.5 - 99) / 101.5))


@pytest.mark.parametrize("changes", [
    {}, {"session": "new_york"}, {"entry": "stop_order"}, {"max_entries": 3}, {"exit": "stop_or_target"},
    {"filter": "relative_volume"}, {"filter": "trend"}, {"filter": "narrow_range"},
])
@pytest.mark.parametrize("capital,constant", [(1e3, False), (3e5, True)])
def test_two_session_engines_agree(changes, capital, constant):
    data, minutes = noisy_world(12, 140)
    params = STRATEGIES["opening_range"].normalise({"session": "utc", **changes})
    rules = Liquidity(fee_tiers=((0, 10), (5e3, 5)), latency_bars=1, flow_bars=30)
    tape = minute_tape(data, minutes, rules)
    fast = run_sessions(data, minutes, tape, params, rules, 31, capital, constant)
    slow = run_sessions_slowly(data, minutes, tape, params, rules, 31, capital, constant)
    assert np.abs(fast.result.equity / slow - 1).max() < 1e-10 and len(fast.trades) > 10


def test_new_york_sessions_follow_daylight_saving_and_holidays():
    size = 400
    first = np.datetime64("2023-01-01", "D")
    dates = first + np.arange(size)
    minutes = MinuteData(int(first.astype(np.int64)) * 1440, *(np.ones(size * 1440) for _ in range(5)))
    data = MarketData(
        dates=dates, symbols=("X",), close=np.ones((size, 1)), dividend=np.zeros((size, 1)),
        split=np.ones((size, 1)), cash_growth=np.ones(size), calendar="24x7",
    )
    table = session_table(data, minutes, "new_york", 0)
    clock = {str(dates[d]): (int(o) % 1440, int(e) - int(o)) for d, o, e in zip(table.day, table.open, table.end)}
    assert clock["2023-03-10"] == (14 * 60 + 30, 390) and clock["2023-03-13"] == (13 * 60 + 30, 390)
    assert "2023-07-04" not in clock and "2023-03-11" not in clock


def test_leaving_out_trades_replaces_them_with_cash():
    data, minutes = noisy_world(15, 120)
    targets = np.full((120, 1), np.nan)
    targets[31:] = (np.random.default_rng(2).random((89, 1)) < 0.5).astype(float)
    rules = Liquidity(latency_bars=2)
    result = run_orders(data, minute_tape(data, minutes, rules), targets, rules, 31, 1e4).result
    everything = equity_without(result, range(len(result.trips)))
    assert everything == pytest.approx(1e4 * np.cumprod(result.cash_growth), rel=1e-9)
    assert equity_without(result, []) == pytest.approx(result.equity)
    table = trade_dependence(result, 365)
    best = [r for r in table["rows"] if r["removed"] == "best"]
    assert [r["count"] for r in best] == [1, 5, 10] and best[0]["cagr"] > best[1]["cagr"] > best[2]["cagr"]
    gains = sorted((math.log(t["after"] / t["before"] / t["idle"]) for t in result.trips), reverse=True)
    expected = result.equity[-1] / result.equity[0] / math.exp(gains[0])
    assert best[0]["final_value_of_1"] == pytest.approx(expected)


@pytest.mark.parametrize("constant", [False, True])
@pytest.mark.parametrize("kind", ["orders", "sessions"])
def test_leaving_out_every_trade_leaves_cash_in_both_account_modes(kind, constant):
    data, minutes = noisy_world(33, 120)
    rules = Liquidity(latency_bars=1, fee_tiers=((0, 40),), flow_bars=30)
    tape = minute_tape(data, minutes, rules)
    if kind == "orders":
        targets = np.full((120, 1), np.nan)
        targets[31:] = (np.random.default_rng(2).random((89, 1)) < 0.5).astype(float)
        result = run_orders(data, tape, targets, rules, 31, 1e5, constant).result
    else:
        params = STRATEGIES["opening_range"].normalise({"session": "utc", "exit": "stop_or_target", "daily_risk": 0.05, "target_multiple": 5.0})
        result = run_sessions(data, minutes, tape, params, rules, 31, 1e5, constant).result
    assert any(t["exit"] > t["entry"] for t in result.trips) and len(result.trips) > 8
    assert abs(result.equity[-1] / 1e5 - 1) > 0.003
    everything = equity_without(result, range(len(result.trips)))
    assert everything == pytest.approx(1e5 * np.cumprod(result.cash_growth), rel=1e-9)


def test_the_capacity_sentence_stops_at_the_first_size_that_fails():
    from quantlab.order_analysis import capacity_limit

    def row(capital, cagr, filled, sharpe=1.0):
        return {"capital": capital, "cagr": cagr, "filled": filled, "sharpe": sharpe}

    fine = [row(1, 0.10, 1.0), row(2, 0.095, 0.8), row(3, 0.05, 0.7), row(4, 0.12, 0.1)]
    assert capacity_limit(fine)["largest_workable_size"] == 2
    thin = [row(1, 0.10, 1.0), row(2, 0.11, 0.4)]
    assert capacity_limit(thin)["largest_workable_size"] == 1 and "not filled" in capacity_limit(thin)["limit"]
    assert capacity_limit([row(1, -0.4, 1.0, -2.0), row(2, -0.01, 0.0, -1.0)])["largest_workable_size"] is None


def test_regime_rows_add_up_and_use_only_the_day_before():
    data = random_market(16)
    targets = STRATEGIES["ma_timing"].decide(data, STRATEGIES["ma_timing"].normalise({"lookback_months": 6}))
    start = int(np.flatnonzero(~np.isnan(targets[:, 0]))[0])
    mine = run_vector(data, targets, Execution(), start)
    once = np.full(data.close.shape, np.nan)
    once[start] = 1.0
    hold = run_vector(data, once, Execution(), start)
    rows = regime_table(data, mine, hold, start)
    total = math.log(mine.equity[-1] / mine.equity[0]) / ((mine.dates[-1] - mine.dates[0]).astype(int) / 365.25)
    for kind in {r["kind"] for r in rows}:
        part = [r for r in rows if r["kind"] == kind]
        assert sum(r["strategy_log_growth_per_year"] for r in part) == pytest.approx(total)
        assert sum(r["share_of_time"] for r in part) == pytest.approx(1.0)
    from quantlab.stats.regimes import regime_labels

    whole = regime_labels(data)
    part = regime_labels(data.head(1500))
    for name in whole:
        assert (whole[name][:1500] == part[name]).all()


def test_large_orders_without_a_fill_model_are_not_called_tradable():
    data = random_market(17)
    targets = STRATEGIES["down_streak"].decide(data, {"length": 1})
    small = size_check(data, run_vector(data, targets, Execution(), 40), 40)
    large = size_check(data, run_vector(data, targets, Execution(initial_capital=1e9), 40), 40)
    assert small["verified"] and not large["verified"] and large["largest_order_as_share_of_average_day"] > 1
    assert after_size_check("executable", "x", large)[0] == "reference"
    assert after_size_check("executable", "x", small) == ("executable", "x")


def minute_rows(days: int, seed: int = 5) -> pd.DataFrame:
    _, minutes = noisy_world(seed, days)
    return pd.DataFrame(
        {
            "timestamp": (np.arange(minutes.size) + providers.MINUTES_FROM // 60) * 60,
            **{n: getattr(minutes, n) for n in ("open", "high", "low", "close", "volume")},
        }
    )


def test_minute_files_are_joined_checked_and_cut_to_whole_days():
    table = minute_rows(4)
    old = gzip.compress(table.iloc[: 2 * 1440 + 300].to_csv(index=False).encode())
    new = table.iloc[2 * 1440 : 3 * 1440 + 700].to_csv(index=False).encode()
    frame, note = parse_bitstamp_minutes((old, new))
    assert len(frame) == 3 * 1440 and check_minutes(frame)["passed"] and note["volume_unit"] == "bitcoin"
    daily, _ = parse_bitstamp((old, new))
    closes = frame["close"].to_numpy()[1439::1440]
    assert closes == pytest.approx(daily["close"].to_numpy()[: len(closes)])
    broken = frame.drop(index=range(50, 60)).reset_index(drop=True)
    assert "breaks" in check_minutes(broken)["problems"][0]
    moved = frame.copy()
    quiet = int(np.flatnonzero(moved["volume"] == 0)[0])
    moved.loc[quiet, "close"] *= 1.5
    moved.loc[quiet, "high"] *= 1.5
    assert any("without any trade" in p for p in check_minutes(moved)["problems"])
    with pytest.raises(DataError):
        parse_bitstamp_minutes((table.rename(columns={"open": "o"}).to_csv(index=False).encode(),))


@pytest.fixture
def minute_lab(lab, monkeypatch):
    days = 1400
    rng = np.random.default_rng(21)
    first = providers.MINUTES_FROM // 60
    count = days * 1440
    empty = rng.random(count) < 0.1
    close = 100 * np.exp(np.cumsum(np.where(empty, 0.0, rng.normal(0, 0.0006, count))))
    opens = np.concatenate(([100.0], close[:-1]))
    frame = pd.DataFrame(
        {
            "minute": np.arange(count) + first,
            "open": opens,
            "high": np.maximum(opens, close) * np.where(empty, 1.0, 1.0003),
            "low": np.minimum(opens, close) * np.where(empty, 1.0, 0.9997),
            "close": close,
            "volume": np.where(empty, 0.0, np.round(rng.exponential(3.0, count), 8) + 1e-8),
        }
    )
    dates = (np.arange(days) + first // 1440).astype("datetime64[D]")
    shape = frame[["high", "low", "volume"]].to_numpy().reshape(days, 1440, 3)
    daily = pd.DataFrame(
        {
            "date": dates.astype("datetime64[s]"), "open": opens[5::1440], "high": shape[:, :, 0].max(axis=1),
            "low": shape[:, :, 1].min(axis=1), "close": close[1439::1440], "volume": shape[:, :, 2].sum(axis=1),
            "dividend": 0.0, "split": 1.0,
        }
    )
    bars = providers.Fetched(daily, "bars", "24x7", "https://example.test/d", b"d", {"price_basis": "raw", "instrument": "CRYPTOCURRENCY"})
    fine = providers.Fetched(frame, "minutes", "24x7", "https://example.test/m", b"m", {"exchange": "Test"})
    bills = providers.Fetched(bills_frame("2013-01", "2017-01"), "monthly_returns", "monthly", "https://example.test/b", b"b", {})
    monkeypatch.setitem(providers.PROVIDERS, "bitstamp_pinned", lambda s: bars)
    monkeypatch.setitem(providers.PROVIDERS, "bitstamp_minutes_pinned", lambda s: fine)
    monkeypatch.setitem(providers.PROVIDERS, "french_pinned", lambda s: bills)
    submit(lab["con"], batch(idea(universe={"kind": "single_instrument", "symbols": ["BTCUSD"]}, asset_class="crypto")))
    return lab


def order_spec(**changes):
    base = spec(
        strategy={"key": "channel_breakout", "params": {"days": 10}},
        data={
            "market": "crypto",
            "asset": {"provider": "bitstamp_pinned", "symbol": "BTCUSD"},
            "cash": {"provider": "french_pinned", "symbol": "US"},
            "minutes": {"provider": "bitstamp_minutes_pinned", "symbol": "BTCUSD"},
        },
        window={"start": "2013-06-01", "end": None},
        execution={"fill": "next_open", "half_spread_bps": 40, "slippage_bps": 5, "initial_capital": 100000},
        liquidity={
            "fee_tiers": [[0, 40], [10000, 30], [100000, 20]], "half_spread_bps": 5, "impact_coefficient": 0.9,
            "max_participation": 0.1, "latency_bars": 5, "max_wait_bars": 1435, "idle_cash": "none", "capital_mode": "compounding",
            "volume_budget": "per_account",
        },
        rivals=[{"name": "Slower channel", "key": "channel_breakout", "params": {"days": 30}}],
        sensitivity={
            "rule_params": {"days": [10, 20]},
            "liquidity": {"impact_coefficient": [0, 0.9], "idle_cash": ["none", "bills"], "initial_capital": [1000, 1e6]},
            "split_dates": ["2015-01-01"],
        },
        capacity=[1e4, 1e6, 1e8],
    )
    return {**base, **changes}


@pytest.mark.slow
def test_an_order_experiment_runs_reports_and_reproduces(minute_lab):
    con, paths = minute_lab["con"], minute_lab["paths"]
    run_id = run(con, paths, register(con, paths, order_spec(), today="2018-01-01")["id"])
    done = reproduce(con, paths, run_id)
    assert done["identical"] and done["matches"]
    folder = paths.reports / run_id
    result = json.loads((folder / "report.json").read_text())["result"]
    assert result["engine"] == "orders" and result["checks"]["earlier_fills_ignore_later_prices"]["passed"]
    assert result["checks"]["earlier_fills_ignore_later_prices"]["earlier_fills_compared"] > 0
    rows = result["capacity"]["rows"]
    assert rows[0]["buy_and_hold_cagr"] > rows[-1]["buy_and_hold_cagr"]
    assert rows[0]["cagr"] > rows[-1]["cagr"] and rows[0]["costs"]["impact"] < rows[-1]["costs"]["impact"]
    assert result["inference"]["rivals"][0]["decisions_that_differ"] > 0
    assert latest_runs(con)[0]["track"] == "executable"
    fills = pd.read_csv(folder / "fills.csv.gz")
    assert (fills["quantity"] <= 0.1 * fills["volume"] * (1 + 1e-9)).all()
    assert (fills["quantity"] <= 0.1 * fills["recent_volume"] * (1 + 1e-9)).all() and (fills["volume"] > 0).all()
    assert (folder / "orders.csv").exists() and "Account size" in (folder / "report.md").read_text()


def test_a_session_experiment_can_be_tested_against_a_rival(minute_lab):
    con, paths = minute_lab["con"], minute_lab["paths"]
    base = order_spec()
    plan = order_spec(
        strategy={"key": "opening_range", "params": {"session": "utc", "entry": "stop_order"}},
        rivals=[{"name": "Wait for a close", "key": "opening_range", "params": {"session": "utc"}}],
        inference={**base["inference"], "primary_metric": "sharpe_difference_vs_first_rival"},
        liquidity={**base["liquidity"], "latency_bars": 1, "capital_mode": "constant"},
        sensitivity={"liquidity": {"fee_multiplier": [0, 1]}},
        capacity=[1e4, 1e7],
    )
    run_id = run(con, paths, register(con, paths, plan, today="2018-01-01")["id"])
    result = json.loads((paths.reports / run_id / "report.json").read_text())["result"]
    assert result["inference"]["primary_benchmark"] == "Wait for a close" and "Wait for a close" in result["verdict"]["text"]
    assert result["inference"]["clock_price_diagnostic"]["trades"] > 100
    assert result["trade_dependence"]["trades"] == result["execution"]["strategy"]["trades"]
    table = result["sensitivity"]["fee_multiplier"]["rows"]
    assert table[0]["cagr"] > table[1]["cagr"]


@pytest.mark.parametrize("changes,problem", [
    ({"execution": {"fill": "same_close", "half_spread_bps": 0, "slippage_bps": 0}}, "after the signal"),
    ({"sensitivity": {"cost_bps": [1]}}, "sensitivity.liquidity"),
    ({"rivals": [], "inference": {**spec()["inference"], "primary_metric": "sharpe_difference_vs_first_rival"}}, "rival"),
])
def test_bad_order_experiments_are_refused(minute_lab, changes, problem):
    with pytest.raises(ExperimentError, match=problem):
        register(minute_lab["con"], minute_lab["paths"], order_spec(**changes), today="2018-01-01")


@pytest.mark.slow
def test_a_placebo_that_matches_the_rule_never_gets_a_zero_p_value(minute_lab):
    con, paths = minute_lab["con"], minute_lab["paths"]
    params = {"lookback_days": 60, "range_multiple": 3.0, "prominence": 0.05}
    plan = order_spec(
        strategy={"key": "density_breakout", "params": params},
        rivals=[],
        sensitivity={},
        capacity=[1e5, 1e6],
        placebo={"name": "moved levels", "key": "density_levels_shifted", "param": "level_shift", "values": list(range(10, 200, 10))},
    )
    run_id = run(con, paths, register(con, paths, plan, today="2018-01-01")["id"])
    placebo = json.loads((paths.reports / run_id / "report.json").read_text())["result"]["inference"]["placebo"]
    assert placebo["versions"] == 19 and placebo["p_value"] >= 0.05
    assert placebo["p_value"] * 20 == pytest.approx(round(placebo["p_value"] * 20))


def test_moving_the_levels_by_nothing_gives_the_original_rule():
    data, _ = noisy_world(31, 300)
    params = {"lookback_days": 60, "range_multiple": 3.0, "prominence": 0.05}
    rule, placebo = STRATEGIES["density_breakout"], STRATEGIES["density_levels_shifted"]
    original = rule.decide(data, rule.normalise(params))
    same = placebo.decide(data, placebo.normalise({**params, "level_shift": 0}))
    moved = placebo.decide(data, placebo.normalise({**params, "level_shift": 90}))
    assert np.array_equal(original, same, equal_nan=True) and not np.array_equal(original, moved, equal_nan=True)


def test_the_best_possible_rule_still_gets_one_over_n_plus_one():
    from quantlab.order_analysis import Desk, _placebo

    data, minutes = noisy_world(32, 200)
    desk = Desk(order_spec(), data, minutes)
    desk.start = 70
    plan = {"name": "moved levels", "key": "density_levels_shifted", "param": "level_shift", "values": list(range(1, 20))}
    params = {"lookback_days": 60, "range_multiple": 3.0, "prominence": 0.05}
    assert _placebo(desk, plan, params, 1e9, 365)["p_value"] == pytest.approx(1 / 20)


def test_levels_move_by_exactly_the_shift_and_wrap_round(monkeypatch):
    from quantlab.strategies import daily_rules

    size = 40
    close = np.where(np.arange(size) % 2 == 0, 1.0, 3.0)
    data = MarketData(
        dates=np.datetime64("2020-01-01", "D") + np.arange(size), symbols=("X",), close=np.exp(close)[:, None],
        dividend=np.zeros((size, 1)), split=np.ones((size, 1)), cash_growth=np.ones(size), calendar="24x7",
        high=np.exp(close)[:, None], low=np.exp(close)[:, None],
    )
    close = close.copy()
    close[-1] = 1.55
    data = replace(data, close=np.exp(close)[:, None])
    monkeypatch.setattr(daily_rules, "density_peaks", lambda *a: (1.5,))
    rule = STRATEGIES["density_levels_shifted"]
    last = lambda shift: rule.decide(data, rule.normalise({"lookback_days": 30, "level_shift": shift}))[-1, 0]
    assert [last(s) for s in (0, 4, 6, 149, 150)] == [1.0, 1.0, 0.0, 0.0, 1.0]


def test_the_opening_low_control_buys_after_every_falling_session():
    data = random_market(41, last=date(2003, 12, 31))
    fall = data.close[:, 0] < data.open[:, 0]
    data = replace(
        data, low=np.minimum(data.open, data.close) * np.where(np.arange(data.rows) % 3 == 0, 0.98, 1.0)[:, None],
        high=np.maximum(data.open, data.close) * 1.001,
    )
    rule = STRATEGIES["opening_low"]
    control = rule.decide(data, rule.normalise({"low_rule": "none"}))[:, 0]
    filtered = rule.decide(data, rule.normalise({}))[:, 0]
    seen = ~np.isnan(control)
    assert np.array_equal(control[seen] > 0, fall[seen])
    assert (control[seen] >= filtered[seen]).all() and control[seen].sum() > filtered[seen].sum() > 0


@pytest.mark.parametrize("calendar,label", [("monthly", "monthly returns"), ("NYSE", "daily returns")])
def test_f0018_the_shifted_signal_test_names_its_own_frequency(calendar, label):
    from quantlab.stats.rotation import rotation_test

    data = random_market(5)
    if calendar == "monthly":
        rows = np.flatnonzero(data.is_month_end)
        data = MarketData(
            dates=data.dates[rows], symbols=data.symbols, close=data.close[rows], dividend=np.zeros((len(rows), 1)),
            split=np.ones((len(rows), 1)), cash_growth=np.ones(len(rows)), calendar="monthly",
        )
    params = STRATEGIES["ma_timing"].normalise({"lookback_months": 6})
    targets = STRATEGIES["ma_timing"].decide(data, params)
    start = int(np.flatnonzero(~np.isnan(targets[:, 0]))[0])
    fill = "same_close" if calendar == "monthly" else "next_open"
    assert rotation_test(data, targets, Execution(fill=fill), start, 12)["basis"] == label


@pytest.mark.slow
def test_the_test_waits_until_volume_and_volatility_are_known(minute_lab):
    con, paths = minute_lab["con"], minute_lab["paths"]
    plan = order_spec(window={"start": None, "end": None}, sensitivity={}, capacity=[1e4, 1e5], rivals=[])
    run_id = run(con, paths, register(con, paths, plan, today="2018-01-01")["id"])
    window = json.loads((paths.reports / run_id / "report.json").read_text())["result"]["window"]
    assert window["data_first"] == "2013-04-01" and window["first_decision"] == "2013-05-02"


def test_a_session_rule_needs_minutes(seeded_lab):
    plan = spec(strategy={"key": "opening_range", "params": {"session": "utc"}}, sensitivity={})
    with pytest.raises(ExperimentError, match="minute"):
        register(seeded_lab["con"], seeded_lab["paths"], plan, today="2015-06-01")


def test_flagged_runs_stop_counting_and_keep_their_numbers(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    run_id = run(con, paths, register(con, paths, spec(sensitivity={}), today="2015-06-01")["id"])
    before = (paths.reports / run_id / "report.json").read_bytes()
    assert idea_report(con)["tested_ideas"] == 1
    flag_run(con, run_id, "capacity_unverified", "orders were too large")
    assert run_label(con, run_id)["track"] == "reference" and idea_report(con)["tested_ideas"] == 0
    assert (paths.reports / run_id / "report.json").read_bytes() == before
    again = run(con, paths, register(con, paths, spec(sensitivity={}, name="Corrected version"), today="2015-06-01")["id"])
    row = idea_report(con)["ideas"][0]
    raw = next(r["p_value"] for r in latest_runs(con) if r["id"] == again)
    assert row["best_run"] == again and row["tests"] == 2 and row["p_value"] == pytest.approx(min(1.0, 2 * raw))
    with pytest.raises(ValueError, match="already"):
        flag_run(con, run_id, "capacity_unverified", "again")
    with pytest.raises(ValueError, match="no completed run"):
        flag_run(con, "R-0099", "withdrawn", "x")


def test_a_losing_rule_is_called_a_losing_rule():
    assert conclusion("executable", "exploratory", "C", "inconclusive", False, -0.4) == "Lost money, no proven difference"
    assert conclusion("executable", "exploratory", "C", "contradicted", False, -0.4) == "Lost money, worse than its benchmark"
    assert conclusion("executable", "confirmatory", "A", "supported", True, -0.1) == "Lost money, but less than its benchmark"
    assert conclusion("executable", "exploratory", "C", "inconclusive", False, 0.1) == "No proven difference"


def test_nearly_identical_rules_are_named_as_one_piece_of_evidence(seeded_lab):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    submit(con, batch(idea("other", family="momentum")))
    for name, key in (("H-0001", "total_return"), ("H-0002", "price")):
        plan = spec(sensitivity={}, hypothesis=name, strategy={"key": "ma_timing", "params": {"lookback_months": 12, "signal_price": key}})
        run(con, paths, register(con, paths, plan, today="2015-06-01")["id"])
    found = near_copies(con, paths)
    assert overlap_notes(found)[0].startswith("R-0001 and R-0002 make the same decision every time")
    pairs = [{"first": a, "second": b, "same": n, "compared": 200} for a, b, n in (("R-3", "R-5", 199), ("R-1", "R-2", 200), ("R-5", "R-8", 191))]
    assert [n.split(" make")[0] for n in overlap_notes(pairs)] == ["R-1 and R-2", "R-3, R-5 and R-8"] and "95%" in overlap_notes(pairs)[1]
    assert len(found) == 1 and found[0]["same"] == found[0]["compared"] > 100


@pytest.fixture
def order_checker(monkeypatch):
    import importlib
    import sys
    from pathlib import Path

    tools = str(Path(__file__).resolve().parents[1] / "tools")
    monkeypatch.syspath_prepend(tools)
    yield importlib.import_module("independent_check_orders")
    sys.modules.pop("independent_check_orders", None)


@pytest.mark.parametrize("params", [
    None,
    {"session": "utc"},
    {"session": "new_york", "entry": "stop_order", "max_entries": 3},
    {"session": "utc", "exit": "stop_or_target", "filter": "relative_volume"},
    {"session": "new_york", "filter": "narrow_range"},
    {"session": "utc", "filter": "trend"},
])
@pytest.mark.slow
def test_a_separate_checker_accepts_real_logs_and_rejects_changed_ones(minute_lab, order_checker, params):
    con, paths = minute_lab["con"], minute_lab["paths"]
    plan = order_spec(sensitivity={}, capacity=[1e4, 1e6], rivals=[])
    if params:
        plan = {
            **plan, "strategy": {"key": "opening_range", "params": params},
            "liquidity": {**plan["liquidity"], "latency_bars": 1, "capital_mode": "constant" if params["session"] == "utc" else "compounding"},
        }
    run_id = run(con, paths, register(con, paths, plan, today="2018-01-01")["id"])
    folder = paths.reports / run_id
    report = json.loads((folder / "report.json").read_text())
    frame = providers.PROVIDERS["bitstamp_minutes_pinned"]("BTCUSD").frame
    table = {k: frame[n].tolist() for k, n in zip("ohlcv", ("open", "high", "low", "close", "volume"))}
    daily = providers.PROVIDERS["bitstamp_pinned"]("BTCUSD").frame
    bars = [
        dict(day=d.date(), o=o, h=h, l=l, c=c, div=0.0)
        for d, o, h, l, c in zip(daily["date"], daily["open"], daily["high"], daily["low"], daily["close"])
    ]
    bills = {(d.year, d.month): r for d, r in zip(*bill_columns())}
    order_checker.older.raw_bytes = lambda root, digest: b""
    order_checker.older.read_days = lambda payload: bars
    order_checker.older.read_french = lambda payload: ({}, bills)
    report["data"]["minutes"]["meta"].setdefault("minute_files_sha256", {})
    (folder / "report.json").write_text(json.dumps(report))
    order_checker.check(paths.root, run_id, lambda wanted: table)
    fills = pd.read_csv(folder / "fills.csv.gz")
    assert len(fills) > 20
    fills.loc[len(fills) // 2, "price"] *= 1.0001
    fills.to_csv(folder / "fills.csv.gz", index=False)
    with pytest.raises(order_checker.Failure):
        order_checker.check(paths.root, run_id, lambda wanted: table)


def bill_columns():
    frame = bills_frame("2013-01", "2017-01")
    return frame["date"], frame["bill"]
