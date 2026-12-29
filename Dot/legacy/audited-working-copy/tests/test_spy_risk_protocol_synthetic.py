from dataclasses import replace

import numpy as np
import pytest

from quantlab.spy_risk_protocol import (
    COST, Dividend, Tape, Ungradable, causal_weights, paired_bootstrap, performance,
    score_synthetic, simulate, timing_signals, value_rebalance, verdict,
)


def synthetic_tape(dates, price=None, close=None, splits=None, dividends=()):
    dates = np.asarray(dates, dtype="datetime64[D]")
    n = len(dates)
    price = np.full(n, 100.) if price is None else np.array(price, dtype=float)
    close = price.copy() if close is None else np.array(close, dtype=float)
    splits = np.ones(n) if splits is None else np.array(splits, dtype=float)
    starts = dates.astype("datetime64[m]") + np.timedelta64(14, "h")
    ends = dates.astype("datetime64[m]") + np.timedelta64(21, "h")
    known = starts - np.timedelta64(1, "h")
    return Tape(dates, dates.copy(), price, close, splits, starts, ends, starts.copy(),
                ends.copy(), known, starts - np.timedelta64(1, "m"), tuple(dividends))


def monthly_tape(n_boundaries=193):
    months = np.arange(np.datetime64("2000-01"), np.datetime64("2000-01") + np.timedelta64(n_boundaries, "M"))
    anchors = months.astype("datetime64[D]")
    dates = np.column_stack((anchors, anchors + np.timedelta64(14, "D"), anchors + np.timedelta64(27, "D"))).ravel()
    dates = np.r_[dates, (months[-1] + np.timedelta64(1, "M")).astype("datetime64[D]")]
    t = np.arange(len(dates))
    price = 100 * np.exp(.0008 * t + .15 * np.sin(t / 9.5) + .021 * np.cos(t / 2.7))
    return synthetic_tape(dates, price)


def recordings(tape):
    return tape.closes_at[tape.month_ends()] + np.timedelta64(1, "m")


def test_signal_strict_tie_and_split_only_common_basis():
    tape = monthly_tape(13)
    closes = np.full(len(tape.date), 100.)
    ends = tape.month_ends()
    splits = np.ones(len(tape.date))
    split_date = ends[10] + 1
    splits[split_date] = 2.
    closes[split_date:] = 50.
    t = replace(tape, close=closes, split=splits)
    got_ends, actual = timing_signals(t, recordings(t))
    assert np.array_equal(ends, got_ends)
    assert np.isnan(actual[:11]).all() and actual[11] == 0.
    thirds = replace(tape, close=np.full(len(tape.date), .3))
    assert timing_signals(thirds, recordings(thirds))[1][11] == 0.
    closes[ends[11]] = 60.
    assert timing_signals(replace(t, close=closes), recordings(t))[1][11] == 1.
    # A split later in the series cannot adjust an already-recorded signal.
    splits[ends[11] + 1] = 7.
    assert timing_signals(replace(t, close=closes, split=splits), recordings(t))[1][11] == 1.


def test_self_financing_open_rebalance_and_terminal_liquidation():
    target, traded, fee = value_rebalance(100., 0., 1., COST)
    assert target == pytest.approx(100 / (1 + COST))
    assert traded == pytest.approx(target)
    assert target + fee == pytest.approx(100.)
    half, traded, fee = value_rebalance(100., 100., .5, COST)
    assert half == pytest.approx(.5 * (100 - fee))
    assert traded == pytest.approx(100 - half)
    assert value_rebalance(100., 50., .5, COST) == (50., 0., 0.)

    tape = synthetic_tape(["2000-01-03", "2000-01-04", "2000-01-05"], [100., 110., 110.])
    path = simulate(tape, 0, 2, {0: 1.}, initial=100., rate=COST)
    assert path.pre_nav[0] == 100.
    assert path.post_nav[0] == pytest.approx(100 / (1 + COST))
    assert path.shares[-1] == 0.
    assert path.post_nav[-1] == pytest.approx(100 * 1.1 * (1 - COST) / (1 + COST))
    assert path.entry_factor == pytest.approx(1 / (1 + COST))
    assert path.terminal_factor == pytest.approx(1 - COST)
    assert np.prod(1 + path.daily) == pytest.approx(path.post_nav[-1] / 100.)
    assert path.fees[1] == 0.


def test_dividend_entitlement_split_receivable_payment_and_final_open():
    dates = ["2000-01-03", "2000-01-04", "2000-01-05", "2000-01-06", "2000-01-07"]
    div = Dividend("one", np.datetime64(dates[1]), 1., np.datetime64("2000-01-02T12:00"), np.datetime64("2000-01-05T18:00"))
    tape = synthetic_tape(dates, [100., 50., 50., 50., 50.], splits=[1, 2, 1, 1, 1], dividends=[div])
    path = simulate(tape, 0, 4, {0: 1., 1: 1.}, initial=100., rate=0.)
    assert path.shares.tolist() == pytest.approx([1., 2., 2., 2., 0.])
    assert path.receivables.tolist() == pytest.approx([0., 2., 2., 0., 0.])
    assert path.cash.tolist() == pytest.approx([0., 0., 0., 2., 102.])
    assert path.post_nav.tolist() == pytest.approx([100., 102., 102., 102., 102.])
    # The cash-only portfolio that buys at the ex-date is not entitled.
    bought_on_ex = simulate(tape, 1, 4, {1: 1.}, initial=100., rate=0.)
    assert bought_on_ex.receivables.tolist() == [0., 0., 0., 0.]
    assert bought_on_ex.post_nav[-1] == pytest.approx(100.)
    # A terminal receivable remains an asset, not borrowed investable cash.
    outstanding = replace(tape, dividends=(replace(div, paid_at=np.datetime64("2000-01-10T18:00")),))
    path = simulate(outstanding, 0, 4, {0: 1., 1: 1.}, initial=100., rate=0.)
    assert path.cash[-1] == pytest.approx(100.) and path.receivables[-1] == pytest.approx(2.)
    assert path.post_nav[-1] == pytest.approx(102.)


def test_independent_bisection_portfolio_replay_with_gaps_and_costs():
    tape = synthetic_tape(["2000-01-03", "2000-01-04", "2000-01-05", "2000-01-06", "2000-01-07"],
                          [10., 11., 5., 4., 9.], splits=[1, 1, 2, 1, 1])
    plan = {0: .2, 2: .7, 3: .1}
    actual = simulate(tape, 0, 4, plan, initial=100., rate=COST)
    cash, shares, marks, gross, fee_values = 100., 0., [], [], []
    for i, p in enumerate(tape.open):
        shares *= tape.split[i]
        prev = shares * p
        total = cash + prev
        if i == 4 or i in plan:
            weight = 0. if i == 4 else plan[i]
            low, high = 0., total
            for _ in range(100):
                x = (low + high) / 2
                if x > weight * (total - COST * abs(x-prev)):
                    high = x
                else:
                    low = x
            target = (low + high) / 2
            fee = COST * abs(target-prev)
            shares, cash = target / p, total - target - fee
        else:
            fee = 0.
        gross.append(total)
        marks.append(cash+shares*p)
        fee_values.append(fee)
    assert np.allclose(actual.pre_nav, gross, rtol=1e-12, atol=1e-10)
    assert np.allclose(actual.post_nav, marks, rtol=1e-12, atol=1e-10)
    assert np.allclose(actual.fees, fee_values, rtol=1e-12, atol=1e-10)


def test_60_completed_return_cutoff_matches_independent_shadow_slices():
    tape = monthly_tape()
    record = recordings(tape)
    ends, signals = timing_signals(tape, record)
    first = 72
    weight, paired = causal_weights(tape, ends, signals, record, first, first+3)
    # First decision uses warmup intervals 0:60; next decision uses 1:61.
    independent = [min(1., np.std(paired[i:i+60,0], ddof=1) / np.std(paired[i:i+60,1], ddof=1)) for i in range(3)]
    assert weight == pytest.approx(independent)
    # Vary the next open, all later closes, and the future split. The first
    # already-recorded decision and comparator weight remain bit-identical.
    next_open = ends[first]+1
    prices, closes, splits = tape.open.copy(), tape.close.copy(), tape.split.copy()
    prices[next_open:] *= 1.2
    closes[next_open:] *= .83
    splits[next_open+4] = 3.
    future = replace(tape, open=prices, close=closes, split=splits)
    _, signal_new = timing_signals(future, record)
    weight_new, _ = causal_weights(future, ends, signal_new, record, first, first+3)
    assert np.array_equal(signals[:first+1], signal_new[:first+1], equal_nan=True)
    assert weight[0] == weight_new[0]


def test_invalid_or_late_inputs_ungradable_not_missing_metrics_exception():
    tape = monthly_tape()
    ends = tape.month_ends()
    record = recordings(tape)
    first = 72
    late = record.copy()
    late[first] = tape.auction_cutoff[ends[first]+1]
    result = score_synthetic(tape, late, tape.date[ends[first]], bootstrap=False)
    assert result["verdict"]["outcome"] == "Ungradable"
    assert "late" in result["verdict"]["reason"]
    bad_avail = tape.open_available_at.copy()
    bad_avail[ends[first-1]+1] = record[first]+np.timedelta64(1,"m")
    t = replace(tape, open_available_at=bad_avail)
    signals = timing_signals(t, record)[1]
    with pytest.raises(Ungradable, match="late paired returns"):
        causal_weights(t, ends, signals, record, first, first+2)
    missing = tape.open.copy(); missing[20] = np.nan
    result = score_synthetic(replace(tape, open=missing), record, tape.date[ends[first]], bootstrap=False)
    assert result["verdict"]["outcome"] == "Ungradable"
    assert "invalid open" in result["verdict"]["reason"]
    assert verdict(None, None, None, None, False, "locked integrity reason") == {
        "outcome": "Ungradable", "reason": "locked integrity reason"}
    assert verdict(.049, .02, .1, .1, True)["outcome"] == "Miss"
    assert verdict(.055, -.01, .05, -.01, True)["outcome"] == "Inconclusive"
    assert verdict(.055, -.01, .050001, -.014999, True)["outcome"] == "Supports the risk objective"


def test_paired_bootstrap_keeps_entry_and_exit_cost_once_and_seed_is_stable():
    dates = np.arange(np.datetime64("2000-01"), np.datetime64("2000-01")+np.timedelta64(121,"M")).astype("datetime64[D]")
    tape = synthetic_tape(dates)
    a = simulate(tape, 0, 120, {0: 0.}, initial=100., rate=COST)
    b = simulate(tape, 0, 120, {0: 1.}, initial=100., rate=COST)
    exact = performance(b)["drawdown"] - performance(a)["drawdown"]
    annualized = performance(a)["cagr"] - performance(b)["cagr"]
    for block in (6,12,24):
        result = paired_bootstrap(a,b,np.arange(121),block=block,reps=20)
        assert result == paired_bootstrap(a,b,np.arange(121),block=block,reps=20)
        assert result["benefit_lower"] == pytest.approx(exact)
        assert result["growth_lower"] == pytest.approx(annualized)


def test_full_lock_runs_only_synthetic_120_month_intervals():
    tape = monthly_tape()
    ends = tape.month_ends()
    times = recordings(tape)
    times[-1] = np.datetime64("NaT")  # predetermined liquidation requires no new target
    result = score_synthetic(tape, times, tape.date[ends[72]], bootstrap=True, reps=8)
    assert result["verdict"]["outcome"] == "Ungradable"  # synthetic reduced bootstrap, no claim
    assert len(result["matched_weights"]) == 120
    assert len(result["opening_positions"]) == 121
    assert set(result["performance"]) == {"timing","matched","spy","fixed70"}
    assert set(result["uncertainty"]) == {"6","12","24"}
    assert result["treasury_cash_sensitivity"]["status"] == "missing"
    assert result["cost_sensitivity_10bps"]["spy"]["costs_dollars"] > result["performance"]["spy"]["costs_dollars"]
