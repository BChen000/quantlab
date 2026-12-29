from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from conftest import random_market
from quantlab.data.calendar import nyse_sessions
from quantlab.data.market import MarketData
from quantlab.engine import Execution, run_event, run_vector
from quantlab.engine.audit import audit_lookahead, reconcile
from quantlab.strategies import get_strategy

MA = get_strategy("ma_timing").decide
MIX = get_strategy("fixed_mix").decide
FREE = Execution(half_spread_bps=0, slippage_bps=0)


def tiny(opens, closes, dividend=None, split=None, cash=None) -> MarketData:
    rows = len(closes)
    column = lambda v, d: np.array(v if v is not None else [d] * rows, dtype=float)[:, None]
    return MarketData(
        dates=nyse_sessions(date(2020, 1, 2), date(2020, 12, 31))[:rows],
        symbols=("X",),
        open=column(opens, 0),
        close=column(closes, 0),
        dividend=column(dividend, 0.0),
        split=column(split, 1.0),
        cash_growth=np.array(cash if cash is not None else [1.0] * rows, dtype=float),
        calendar="NYSE",
        volume=np.full((rows, 1), 1e6),
    )


def fixed(values):
    table = np.array([np.nan if v is None else v for v in values], dtype=float)[:, None]
    return table, lambda data, params: table[: data.rows]


def test_hand_worked_trade_with_costs():
    data = tiny([100, 110, 120], [105, 115, 126], cash=[1, 1.001, 1.002])
    targets, decide = fixed([1.0, None, 0.0])
    rules = Execution(half_spread_bps=10, slippage_bps=10, initial_capital=1000)
    bought = 1000 * 1.001 / 1.002
    expected = [1000, bought * 115 / 110, bought * 126 / 110]
    assert np.allclose(run_vector(data, targets, rules, 0).equity, expected, rtol=1e-12)
    assert np.allclose(run_event(data, decide, {}, rules, 0).equity, expected, rtol=1e-12)


def test_hand_worked_exit():
    data = tiny([100, 100, 90, 80], [100, 100, 95, 85], cash=[1, 1, 1, 1.01])
    targets, decide = fixed([1.0, 0.0, None, None])
    rules = Execution(half_spread_bps=50, slippage_bps=50, initial_capital=100)
    shares = 100 / 1.01 / 100
    cash = shares * 90 * 0.99
    expected = [100, 100 / 1.01, cash, cash * 1.01]
    assert np.allclose(run_vector(data, targets, rules, 0).equity, expected, rtol=1e-12)
    assert np.allclose(run_event(data, decide, {}, rules, 0).equity, expected, rtol=1e-12)


def test_signal_day_price_is_never_traded_with_next_open():
    calm = tiny([100, 100, 100], [100, 100, 100])
    spike = tiny([100, 100, 100], [500, 100, 100])
    targets, _ = fixed([1.0, None, None])
    assert np.array_equal(run_vector(calm, targets, FREE, 0).equity, run_vector(spike, targets, FREE, 0).equity)


@pytest.mark.parametrize("fill", ["next_open", "next_close", "same_close"])
@pytest.mark.parametrize("assets", [1, 3])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_two_engines_agree(fill, assets, seed):
    data = random_market(seed, assets)
    rules = Execution(fill=fill, half_spread_bps=7, slippage_bps=11)
    for decide, params in ((MA, {"lookback_months": 10}), (MIX, {"weights": [0.7 / assets] * assets})):
        targets = decide(data, params)
        start = int(np.flatnonzero(~np.isnan(targets).any(axis=1))[0])
        fast = run_vector(data, targets, rules, start)
        slow = run_event(data, decide, params, rules, start)
        assert reconcile(fast.equity, slow.equity)["passed"]
        assert np.allclose(fast.weights, slow.weights, atol=1e-10)
        assert np.allclose(fast.traded, slow.traded, atol=1e-10)
        assert np.allclose(fast.costs, slow.costs, atol=1e-10)


def test_buy_and_hold_equals_total_return(market):
    targets = MIX(market, {"weights": [1.0]})
    start = int(np.flatnonzero(~np.isnan(targets[:, 0]))[0])
    rules = replace(FREE, fill="same_close")
    closes_only = replace(market, open=None)
    run = run_vector(closes_only, targets, rules, start)
    index = market.total_return_index()[start:, 0]
    assert np.allclose(run.equity / run.equity[0], index / index[0], rtol=1e-12)
    reinvested_at_open = run_vector(market, targets, rules, start)
    assert np.allclose(run.equity, reinvested_at_open.equity, rtol=1e-3)


def test_all_cash_equals_bills(market):
    targets = MIX(market, {"weights": [0.0]})
    run = run_vector(market, targets, Execution(), 0)
    assert np.allclose(run.equity / run.equity[0], market.cash_index(), rtol=1e-12)
    assert np.allclose(run.excess_returns, 0, atol=1e-14)


def test_split_and_dividend_do_not_create_money():
    plain = tiny([100, 100, 100, 100], [100, 100, 100, 100])
    action = tiny([100, 50, 49, 49], [100, 50, 49, 49], dividend=[0, 0, 1, 0], split=[1, 2, 1, 1])
    targets, decide = fixed([1.0, None, None, None])
    rules = replace(FREE, fill="same_close")
    assert np.allclose(run_vector(plain, targets, rules, 0).equity, run_vector(action, targets, rules, 0).equity)
    kept_as_cash = run_event(action, decide, {}, replace(rules, reinvest_dividends=False), 0)
    assert np.allclose(kept_as_cash.equity, 100_000)


def test_costs_only_reduce_wealth(market):
    targets = MA(market, {"lookback_months": 6})
    start = int(np.flatnonzero(~np.isnan(targets[:, 0]))[0])
    ends = [
        run_vector(market, targets, Execution(half_spread_bps=c, slippage_bps=0), start).equity[-1]
        for c in (0, 5, 20, 80)
    ]
    assert ends == sorted(ends, reverse=True) and ends[0] > ends[-1]


def test_whole_share_account_never_borrows(market):
    rules = Execution(whole_shares=True, reinvest_dividends=False, commission_per_share=0.005, initial_capital=5_000)
    seen = []
    original = run_event(market, MA, {"lookback_months": 6}, rules, 200)
    seen.append((1 - original.weights.sum(axis=1)).min())
    assert min(seen) >= -1e-12


def test_volume_limit_spreads_an_order_over_days():
    data = replace(tiny([10] * 6, [10] * 6), volume=np.full((6, 1), 1000.0))
    _, decide = fixed([1.0, None, None, None, None, None])
    rules = replace(FREE, max_participation=0.1, initial_capital=3_000)
    held = run_event(data, decide, {}, rules, 0).weights[:, 0] * 3_000 / 10
    assert np.allclose(held, [0, 100, 200, 300, 300, 300])


def test_shorts_and_leverage_are_refused(market):
    for weight in (-0.1, 1.2):
        targets = np.full(market.close.shape, np.nan)
        targets[5] = weight
        with pytest.raises(ValueError):
            run_vector(market, targets, Execution(), 0)


def test_audit_passes_honest_rule(market):
    assert audit_lookahead(market, MA, {"lookback_months": 12})["passed"]
    assert audit_lookahead(market, MA, {"lookback_months": 12, "offset_days": 5})["passed"]


def test_audit_catches_cheats(market):
    def peek_one_day(data, params):
        out = np.full(data.close.shape, np.nan)
        out[:-1] = data.close[1:] > data.close[:-1]
        return out

    def full_sample_scaling(data, params):
        rows = np.flatnonzero(data.is_month_end)
        out = np.full(data.close.shape, np.nan)
        out[rows] = data.close[rows] > data.close.mean()
        return out

    def month_end_from_next_row(data, params):
        months = data.dates.astype("datetime64[M]")
        last = np.concatenate((months[1:] != months[:-1], [True]))
        out = np.full(data.close.shape, np.nan)
        out[last] = 1.0
        return out

    for cheat in (peek_one_day, full_sample_scaling, month_end_from_next_row):
        assert not audit_lookahead(market, cheat, {})["passed"]


def test_moving_average_by_hand():
    closes = np.array([10.0, 12, 11, 9, 13, 14])
    ends = np.array(["2020-01-31", "2020-02-29", "2020-03-31", "2020-04-30", "2020-05-31", "2020-06-30"], dtype="datetime64[D]")
    data = MarketData(
        dates=ends, symbols=("X",), close=closes[:, None], dividend=np.zeros((6, 1)), split=np.ones((6, 1)),
        cash_growth=np.ones(6), calendar="monthly",
    )
    out = MA(data, {"lookback_months": 3})[:, 0]
    assert np.isnan(out[:2]).all()
    assert out[2:].tolist() == [0.0, 0.0, 1.0, 1.0]


def test_flat_market_ties_go_to_cash():
    ends = np.arange("2020-01", "2021-03", dtype="datetime64[M]").astype("datetime64[D]")
    rows = len(ends)
    data = MarketData(
        dates=ends, symbols=("X",), close=np.full((rows, 1), 50.0), dividend=np.zeros((rows, 1)),
        split=np.ones((rows, 1)), cash_growth=np.ones(rows), calendar="monthly",
    )
    assert np.nansum(MA(data, {"lookback_months": 12})) == 0
