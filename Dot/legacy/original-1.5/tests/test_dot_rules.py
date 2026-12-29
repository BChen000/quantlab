import gzip
import json
import math
import shutil
from dataclasses import replace
from datetime import date

import numpy as np
import pandas as pd
import pytest
from scipy import signal as scipy_signal
from scipy import stats as scipy_stats

from conftest import batch, idea, random_market, spec
from quantlab.analysis import PAYLOAD_VERSION, analyse
from quantlab.data import providers
from quantlab.data.market import MarketData
from quantlab.data.providers import DataError, parse_bitstamp
from quantlab.data.quality import check_bars
from quantlab import history
from quantlab.db import connect, integrity_problems, log_event
from quantlab.engine import Execution, run_event, run_vector
from quantlab.engine.audit import audit_lookahead
from quantlab.experiment import ExperimentError, _older, register, reproduce, run
from quantlab.history import use_history
from quantlab.intake import submit
from quantlab.paths import Paths
from quantlab.reviews import ingest_reviews
from quantlab.stats.metrics import sharpe
from quantlab.stats.rotation import rotation_test
from quantlab.stats.sharpe_test import sharpe_difference_test
from quantlab.stats.timing import circular_shift_test, monthly_schedule
from quantlab.strategies.registry import STRATEGIES
from quantlab.strategies.daily_rules import density_peaks

RULES = {
    "opening_low": [{}, {"low_rule": "prior_lows"}, {"sessions": 3}],
    "down_streak": [{}, {"length": 1}, {"length": 0}],
    "horizon_timing": [{"minimum_pairs": 24}, {"horizon_months": 3, "minimum_pairs": 24}, {"mode": "reversal"}],
    "density_breakout": [
        {"lookback_days": 40, "prominence": 0.05},
        {"lookback_days": 40, "prominence": 0.05, "bandwidth": "absolute", "range_multiple": 1.0},
        {"lookback_days": 60, "prominence": 0.05, "oldest_weight": 0.1},
    ],
    "channel_breakout": [{}, {"days": 5}],
}
CASES = [(k, p) for k, group in RULES.items() for p in group]


def with_range(data: MarketData, seed: int = 0) -> MarketData:
    rng = np.random.default_rng(seed)
    top = np.maximum(data.open, data.close) * np.exp(rng.uniform(0, 0.004, data.close.shape))
    bottom = np.minimum(data.open, data.close) * np.exp(-rng.uniform(0, 0.004, data.close.shape))
    return replace(data, high=top, low=bottom)


def small(seed: int, last=date(2006, 12, 29)) -> MarketData:
    return with_range(random_market(seed, last=last), seed)


def plain_prices(data: MarketData) -> dict[str, list[float]]:
    scale, factor = [], 1.0
    for ratio in data.split[:, 0]:
        factor *= ratio
        scale.append(factor)
    return {n: [float(v) * s for v, s in zip(getattr(data, n)[:, 0], scale)] for n in ("open", "high", "low", "close")}


def slow_version(key: str, params: dict, data: MarketData) -> list[float | None]:
    p = plain_prices(data)
    o, h, l, c = p["open"], p["high"], p["low"], p["close"]
    size = len(c)
    out: list[float | None] = [None] * size
    if key == "opening_low":
        n = params["sessions"] - 1
        for d in range(n, size):
            before = (l if params["low_rule"] == "prior_lows" else o)[d - n : d]
            out[d] = 1.0 if o[d] < min(before) and c[d] < o[d] else 0.0
    if key == "down_streak":
        n = params["length"]
        for d in range(n, size):
            out[d] = 1.0 if all(c[d - i] < c[d - i - 1] for i in range(n)) else 0.0
    if key == "channel_breakout":
        n, held = params["days"], 0.0
        for d in range(n, size):
            held = 1.0 if c[d] > max(c[d - n : d]) else 0.0 if c[d] < min(c[d - n : d]) else held
            out[d] = held
    if key == "horizon_timing":
        level, total = [], 0.0
        for d in range(size):
            if d:
                total += math.log(data.split[d, 0] * (data.close[d, 0] + data.dividend[d, 0]) / data.close[d - 1, 0])
            level.append(total)
        ends = [d for d in range(size) if data.is_month_end[d]]
        months, span = [level[d] for d in ends], params["horizon_months"]
        for m in range(len(ends)):
            pairs = [
                (months[k] - months[k - span], months[k + span] - months[k]) for k in range(span, m - span + 1)
            ]
            if len(pairs) < params["minimum_pairs"]:
                continue
            now = months[m] - months[m - span]
            slope = np.polyfit([a for a, _ in pairs], [b for _, b in pairs], 1)[0]
            score = {"learned": slope * now, "momentum": now, "reversal": -now}[params["mode"]]
            out[ends[m]] = 1.0 if score > 0 else 0.0
    if key == "density_breakout":
        n, held = params["lookback_days"], 0.0
        logs = [math.log(v) for v in c]
        for d in range(n + 1, size):
            window = np.array(logs[d - n : d])
            ranges = [
                max(math.log(h[i]), logs[i - 1]) - min(math.log(l[i]), logs[i - 1]) for i in range(d - n, d)
            ]
            weights = params["oldest_weight"] + np.arange(n) * (1 - params["oldest_weight"]) / n
            factor = params["range_multiple"] * sum(ranges) / n
            if params["bandwidth"] == "absolute":
                factor /= math.sqrt(float(np.cov(window, aweights=weights)))
            kernel = scipy_stats.gaussian_kde(window, bw_method=factor, weights=weights)
            low, high = window.min(), window.max()
            grid = np.arange(200) * (high - low) / 200 + low
            shape = kernel(grid)
            peaks, _ = scipy_signal.find_peaks(shape, prominence=shape.max() * params["prominence"])
            for level in grid[peaks]:
                if logs[d] > level >= logs[d - 1]:
                    held = 1.0
                elif logs[d] < level <= logs[d - 1]:
                    held = 0.0
            out[d] = held
    return out


@pytest.mark.parametrize("key,params", CASES)
def test_each_rule_matches_a_separate_plain_version(key, params):
    data = small(41, last=date(2002, 12, 31) if key == "density_breakout" else date(2006, 12, 29))
    full = STRATEGIES[key].normalise(params)
    fast = STRATEGIES[key].decide(data, full)[:, 0]
    assert [None if np.isnan(v) else v for v in fast] == slow_version(key, full, data)
    seen = set(fast[~np.isnan(fast)])
    assert seen == ({1.0} if params.get("length") == 0 else {0.0, 1.0})


@pytest.mark.parametrize("key,params", CASES)
def test_rules_never_use_the_future(key, params):
    data = small(42, last=date(2003, 12, 31) if key == "density_breakout" else date(2006, 12, 29))
    definition = STRATEGIES[key]
    assert audit_lookahead(data, definition.decide, definition.normalise(params), cuts=25)["passed"]


def test_the_shortcut_for_the_latest_decision_equals_the_full_rule():
    data = small(43, last=date(2002, 6, 28))
    definition = STRATEGIES["density_breakout"]
    params = definition.normalise({"lookback_days": 40, "prominence": 0.05})
    full = definition.decide(data, params)
    for rows in list(range(30, 60)) + list(range(60, data.rows, 7)):
        assert np.array_equal(definition.latest(data.head(rows + 1), params), full[rows], equal_nan=True)


def test_density_without_highs_and_lows_uses_close_moves():
    data = random_market(44, last=date(2001, 12, 31))
    params = STRATEGIES["density_breakout"].normalise({"lookback_days": 30, "prominence": 0.05})
    narrow = replace(data, high=data.close, low=data.close)
    decide = STRATEGIES["density_breakout"].decide
    assert np.array_equal(decide(data, params), decide(narrow, params), equal_nan=True)
    assert np.isfinite(decide(data, params)[31:]).all()


def test_a_flat_price_has_no_density_peaks():
    params = STRATEGIES["density_breakout"].normalise({})
    assert density_peaks(np.full(365, 1.5), 0.0, params) == ()
    assert density_peaks(np.full(365, 1.5), 0.1, params) == ()


@pytest.mark.parametrize("key,params", CASES)
@pytest.mark.parametrize("fill", ["next_open", "same_close"])
def test_both_engines_agree_on_every_rule(key, params, fill):
    data = small(45, last=date(2002, 12, 31) if key == "density_breakout" else date(2005, 12, 30))
    definition = STRATEGIES[key]
    full = definition.normalise({**params, **({"minimum_pairs": 12} if key == "horizon_timing" else {})})
    targets = definition.decide(data, full)
    start = int(np.flatnonzero(~np.isnan(targets[:, 0]))[0])
    execution = Execution(fill=fill, half_spread_bps=10, slippage_bps=15)
    left = run_vector(data, targets, execution, start).equity
    right = run_event(data, definition.decide, full, execution, start, definition.latest).equity
    assert np.abs(left / right - 1).max() < 1e-10


def test_holding_overnight_earns_only_the_overnight_move():
    data = small(46)
    definition = STRATEGIES["down_streak"]
    params = definition.normalise({"length": 2})
    execution = Execution(fill="same_close", hold="overnight", half_spread_bps=1, slippage_bps=1)
    targets = definition.decide(data, params)
    left = run_vector(data, targets, execution, 2)
    right = run_event(data, definition.decide, params, execution, 2)
    assert np.abs(left.equity / right.equity - 1).max() < 1e-10
    wealth, rate = execution.initial_capital, 2e-4
    held = False
    for day in range(2, data.rows):
        if day > 2:
            if held:
                move = data.split[day, 0] * (data.open[day, 0] + data.dividend[day, 0]) / data.close[day - 1, 0]
                wealth *= move * (1 - rate)
            else:
                wealth *= data.cash_growth[day]
        held = targets[day, 0] == 1.0
        if held:
            wealth /= 1 + rate
    assert left.equity[-1] == pytest.approx(wealth, rel=1e-12)


def test_overnight_needs_a_closing_fill():
    with pytest.raises(ValueError):
        Execution(fill="next_open", hold="overnight")


def test_shifting_signals_never_changes_the_number_of_months_held():
    for fill in ("next_open", "same_close"):
        plan = monthly_schedule(random_market(47), {"lookback_months": 6}, Execution(fill=fill), 200)
        seen = []
        original = type(plan).returns

        class Spy:
            def __getattr__(self, name):
                return getattr(plan, name)

            def returns(self, position, before, after):
                seen.append(position[..., :-1].sum(axis=-1))
                return original(plan, position, before, after)

        out = circular_shift_test(Spy(), 12)
        assert len(set(np.concatenate([np.atleast_1d(s) for s in seen]).tolist())) == 1
        assert out["shifts"] == len(plan.positions(plan.before * plan.after)) - 2


@pytest.mark.parametrize("execution", [
    Execution(fill="next_open", half_spread_bps=10, slippage_bps=10),
    Execution(fill="next_close", half_spread_bps=10, slippage_bps=10),
    Execution(fill="same_close", half_spread_bps=10, slippage_bps=10),
    Execution(fill="same_close", hold="overnight", half_spread_bps=10, slippage_bps=10),
])
def test_rotation_test_replays_the_engine_and_a_slow_loop(execution):
    data = small(48, last=date(2001, 3, 30))
    targets = STRATEGIES["down_streak"].decide(data, {"length": 1})
    start = 5
    result = run_vector(data, targets, execution, start)
    out = rotation_test(data, targets, execution, start, 252)
    assert out["observed_sharpe"] == pytest.approx(sharpe(result.excess_returns, 252), abs=1e-10)
    rate = execution.cost_rate
    legs = []
    for day in range(start + 1, data.rows):
        overnight = data.split[day, 0] * (data.open[day, 0] + data.dividend[day, 0]) / data.close[day - 1, 0]
        legs.append(((overnight, data.cash_growth[day]), (data.close[day, 0] / data.open[day, 0], 1.0)))
    state, held, last = 0.0, [], None
    wanted = {day: targets[day, 0] for day in range(start, data.rows)}
    if execution.fill == "same_close":
        state = wanted[start]
    for day in range(start + 1, data.rows):
        first = state
        if execution.fill == "next_open":
            state = wanted[day - 1]
        if execution.hold == "overnight":
            state = 0.0
        second = state
        held.append((first, second))
        if execution.fill == "same_close":
            state = last = wanted[day]
        if execution.fill == "next_close":
            state = last = wanted[day - 1]
    ratios = []
    size = len(held)
    for move in range(size):
        path = [held[(i - move) % size] for i in range(size)]
        flat = [w for pair in path for w in pair]
        after = flat[1:] + [flat[-1] if last is None else last]
        excess = []
        for i in range(size):
            value = 1 / (1 + rate) if i == 0 and flat[0] else 1.0
            for part in (0, 1):
                w, then = flat[2 * i + part], after[2 * i + part]
                value *= legs[i][part][0] if w else legs[i][part][1]
                value *= 1 / (1 + rate) if then > w else 1 - rate if then < w else 1.0
            excess.append(value - legs[i][0][1])
        ratios.append(np.mean(excess) / np.std(excess, ddof=1) * math.sqrt(252))
    assert out["observed_sharpe"] == pytest.approx(ratios[0], abs=1e-10)
    assert out["average_sharpe_of_shifted_signals"] == pytest.approx(np.mean(ratios[1:]), abs=1e-10)
    assert out["p_value"] == pytest.approx(np.mean(np.array(ratios) >= ratios[0] - 1e-12))


def test_rotation_is_skipped_for_partial_weights():
    data = random_market(49)
    targets = STRATEGIES["fixed_mix"].decide(data, {"weights": [0.5]})
    assert rotation_test(data, targets, Execution(), int(np.flatnonzero(~np.isnan(targets[:, 0]))[0]), 252) is None


def planted(seed: int, boost: float) -> MarketData:
    rng = np.random.default_rng(seed)
    base = random_market(seed, last=date(2009, 12, 31))
    size = base.rows
    opens, closes = np.empty(size), np.empty(size)
    price, streak = 100.0, 0
    for d in range(size):
        lift = boost if streak >= 3 else 0.0
        opens[d] = price * math.exp(rng.normal(0.0, 0.004) + lift)
        closes[d] = opens[d] * math.exp(rng.normal(0.0001, 0.009))
        streak = streak + 1 if closes[d] < price else 0
        price = closes[d]
    zero = np.zeros((size, 1))
    return MarketData(
        dates=base.dates, symbols=("P",), open=opens[:, None], close=closes[:, None], dividend=zero,
        split=zero + 1, cash_growth=np.ones(size), calendar="NYSE",
    )


def test_a_planted_overnight_bounce_is_found_and_plain_noise_is_not():
    plan = spec(
        strategy={"key": "down_streak", "params": {}},
        execution={"fill": "same_close", "hold": "overnight", "half_spread_bps": 0, "slippage_bps": 1},
        sensitivity={},
        rivals=[{"name": "Every night", "key": "down_streak", "params": {"length": 0}}],
    )
    real = analyse(plan, planted(3, 0.006)).payload["inference"]
    assert real["rivals"][0]["p_value"] < 0.02 and real["rivals"][0]["sharpe_difference"] > 0.5
    assert real["signal_shift_test"]["p_value"] < 0.01
    noise = analyse(plan, planted(4, 0.0)).payload["inference"]
    assert noise["rivals"][0]["p_value"] > 0.05 and noise["signal_shift_test"]["p_value"] > 0.05


def test_learned_momentum_finds_planted_reversal():
    rng = np.random.default_rng(5)
    base = random_market(5, last=date(2009, 12, 31))
    months = np.cumsum(np.concatenate(([0], base.is_month_end[:-1].astype(int))))
    drift = np.empty(months.max() + 1)
    drift[0] = 0.05
    for m in range(1, len(drift)):
        drift[m] = -0.9 * drift[m - 1] + rng.normal(0, 0.02)
    moves = drift[months] / 21 + rng.normal(0, 0.001, base.rows)
    close = 100 * np.exp(np.cumsum(moves))[:, None]
    data = replace(base, close=close, open=close, dividend=0 * close, split=0 * close + 1)
    learned = STRATEGIES["horizon_timing"].normalise({"minimum_pairs": 24})
    same = STRATEGIES["horizon_timing"].decide(data, learned)
    reverse = STRATEGIES["horizon_timing"].decide(data, {**learned, "mode": "reversal"})
    rows = ~np.isnan(same[:, 0])
    assert np.array_equal(same[rows], reverse[rows])


def minutes(first_day: int, days: int, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    stamp = first_day * 86400 + 60 * np.arange(days * 1440)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.0005, len(stamp))))
    opens = np.concatenate(([100.0], close[:-1]))
    return pd.DataFrame(
        {
            "timestamp": stamp,
            "open": opens,
            "high": np.maximum(opens, close) * 1.0001,
            "low": np.minimum(opens, close) * 0.9999,
            "close": close,
            "volume": rng.integers(0, 3, len(stamp)).astype(float),
        }
    )


def test_bitcoin_minutes_become_utc_days_with_a_five_minute_delay():
    table = minutes(17000, 6)
    old = gzip.compress(table.iloc[1 : 3 * 1440 + 1].to_csv(index=False).encode())
    new = table.iloc[3 * 1440 - 50 : 5 * 1440 + 700].to_csv(index=False).encode()
    frame, note = parse_bitstamp((old, new))
    assert len(frame) == 5 and str(frame["date"].iloc[0].date()) == "2016-07-18"
    for number in range(5):
        day = table.iloc[number * 1440 + (1 if number == 0 else 0) : (number + 1) * 1440]
        assert frame["open"][number] == pytest.approx(table["open"][number * 1440 + 5], rel=1e-9)
        assert frame["close"][number] == pytest.approx(table["close"][number * 1440 + 1439], rel=1e-9)
        assert frame["high"][number] == pytest.approx(day["high"].max(), rel=1e-9)
        assert frame["volume"][number] == pytest.approx(day["volume"].sum(), rel=1e-9)
    assert check_bars(frame, "24x7")["passed"] and note["instrument"] == "CRYPTOCURRENCY"


def test_bitcoin_gaps_and_strange_files_are_refused():
    table = minutes(17000, 4)
    with pytest.raises(DataError, match="missing"):
        parse_bitstamp((table.drop(index=range(2000, 2003)).to_csv(index=False).encode(),))
    with pytest.raises(DataError, match="layout"):
        parse_bitstamp((table.rename(columns={"open": "o"}).to_csv(index=False).encode(),))
    with pytest.raises(DataError, match="order"):
        parse_bitstamp((table.iloc[::-1].to_csv(index=False).encode(),))


def test_a_missing_day_fails_the_round_the_clock_check():
    frame, _ = parse_bitstamp((minutes(17000, 5).to_csv(index=False).encode(),))
    out = check_bars(frame.drop(index=2).reset_index(drop=True), "24x7")
    assert not out["passed"] and "1 days missing" in out["problems"][0]


def test_ideas_are_sorted_by_what_free_data_can_really_test(lab):
    nothing = {"kind": "unspecified", "symbols": []}
    one = lambda s: {"kind": "single_instrument", "symbols": [s]}
    ideas = [
        idea("book", universe=nothing, asset_class="other", bar_frequency="tick", data_needed=["order_book", "intraday_prices"]),
        idea("range", universe=nothing, asset_class="other", bar_frequency="minute", data_needed=["intraday_prices"]),
        idea("funds", universe=nothing, asset_class="etf", bar_frequency="minute", data_needed=["intraday_prices", "daily_prices"]),
        idea("auction", universe=one("SPY"), bar_frequency="daily", data_needed=["daily_prices", "intraday_prices"]),
        idea("future", universe=one("NQ"), asset_class="futures", bar_frequency="minute", data_needed=["daily_prices", "intraday_prices"]),
        idea("coin", universe=one("BTCUSDT"), asset_class="crypto", bar_frequency="minute", data_needed=["intraday_prices"]),
        idea("plain", universe=nothing, data_needed=["daily_prices"]),
    ]
    families = ("trend", "momentum", "mean_reversion", "seasonality", "volatility", "carry", "value")
    ideas = [{**item, "family": family} for item, family in zip(ideas, families)]
    out = {a["external_id"]: (a["status"], a["reason"]) for a in submit(lab["con"], batch(*ideas))["added"]}
    assert {k: v[0] for k, v in out.items()} == {
        "book": "blocked", "range": "needs_formulation", "funds": "blocked", "auction": "needs_formulation",
        "future": "blocked", "coin": "needs_formulation", "plain": "needs_formulation",
    }
    assert "order book" in out["book"][1] and "no universe" in out["book"][1]
    assert "Bitcoin" in out["range"][1] and "daily prices can test" in out["auction"][1]


def fake_lab_prices(lab, monkeypatch):
    dates = lab["dates"]
    rng = np.random.default_rng(9)
    session = rng.normal(0.0002, 0.008, len(dates))
    night = rng.normal(0.0002, 0.005, len(dates))
    close = 100 * np.exp(np.cumsum(session + night))
    opens = close / np.exp(session)
    frame = pd.DataFrame(
        {
            "date": dates.astype("datetime64[s]"), "open": opens, "high": np.maximum(opens, close) * 1.002,
            "low": np.minimum(opens, close) * 0.998, "close": close, "volume": 1e7, "dividend": 0.0, "split": 1.0,
        }
    )
    item = providers.Fetched(frame, "bars", "NYSE", "https://example.test/bars", b"bars", {"price_basis": "raw"})
    monkeypatch.setitem(providers.PROVIDERS, "lean", lambda symbol: item)


def test_a_daily_rule_runs_reports_and_reproduces(lab, monkeypatch):
    fake_lab_prices(lab, monkeypatch)
    con, paths = lab["con"], lab["paths"]
    submit(con, batch(idea("low", family="mean_reversion")))
    plan = spec(
        strategy={"key": "opening_low", "params": {}},
        sensitivity={"rule_params": {"low_rule": ["prior_opens", "prior_lows"]}, "fills": ["next_open", "same_close"]},
        rivals=[{"name": "Two falls <b>", "key": "down_streak", "params": {"length": 2}}],
    )
    run_id = run(con, paths, register(con, paths, plan, today="2015-06-01")["id"])
    done = reproduce(con, paths, run_id)
    assert done["identical"] and done["matches"]
    folder = paths.reports / run_id
    result = json.loads((folder / "report.json").read_text())["result"]
    assert result["payload_version"] == PAYLOAD_VERSION and len(result["trials"]) == 2
    assert "Two falls &lt;b>" in (folder / "report.md").read_text()
    assert "Two falls \\u003cb\\u003e" in (folder / "report.html").read_text()


def test_daily_rules_cannot_be_forward_tested_yet(seeded_lab):
    from quantlab.experiment import register_forward

    with pytest.raises(ExperimentError, match="every day"):
        register_forward(seeded_lab["con"], seeded_lab["paths"], spec(strategy={"key": "opening_low", "params": {}}), 60, today="2015-06-01")


def test_a_rival_that_starts_later_is_refused():
    plan = spec(sensitivity={}, rivals=[{"name": "Too slow", "key": "ma_timing", "params": {"lookback_months": 40}}])
    with pytest.raises(ValueError, match="first day"):
        analyse(plan, random_market(50))


def test_buy_and_hold_starts_on_the_same_day_as_a_daily_rule():
    data = small(51)
    plan = spec(strategy={"key": "opening_low", "params": {}}, sensitivity={}, window={"start": "2001-02-14", "end": None})
    out = analyse(plan, data)
    hold = out.portfolios["buy_and_hold"]
    assert str(hold.dates[0]) == "2001-02-14" and hold.weights[1, 0] == pytest.approx(1.0)


def test_an_earlier_copy_of_the_history_changes_nothing(seeded_lab, tmp_path):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    con.commit()
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    old = Paths(tmp_path / "old")
    shutil.copytree(paths.root, old.root, ignore=shutil.ignore_patterns("old", "*.lock"))
    first = run(con, paths, register(con, paths, spec(sensitivity={}), today="2015-06-01")["id"])
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    done = use_history(paths, old.root)
    assert done["previous"] is None and done["set_aside"] == []
    twin = connect(paths.db)
    assert twin.execute("SELECT id FROM runs").fetchone()["id"] == first
    twin.close()


def test_runs_that_only_the_new_folder_has_are_named(seeded_lab, tmp_path):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    con.commit()
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    old = Paths(tmp_path / "old")
    shutil.copytree(paths.root, old.root, ignore=shutil.ignore_patterns("old", "*.lock"))
    twin = connect(old.db)
    submit(twin, batch(idea("mine", family="momentum")))
    twin.close()
    run(con, paths, register(con, paths, spec(sensitivity={}), today="2015-06-01")["id"])
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    done = use_history(paths, old.root)
    assert done["set_aside"] == ["R-0001"] and (done["previous"] / "reports" / "R-0001" / "report.json").exists()
    twin = connect(paths.db)
    assert integrity_problems(twin) == []
    twin.close()


def test_rules_that_almost_always_agree_get_no_range():
    rng = np.random.default_rng(8)
    first = rng.normal(0.005, 0.04, 240)
    second = first.copy()
    second[100:104] += 0.03
    out = sharpe_difference_test(first, second, 12, 6, 2000, 1)
    assert out["resamples_without_a_difference"] > 0.05
    assert "resamples_without_a_difference" not in sharpe_difference_test(first, rng.normal(0.005, 0.04, 240), 12, 6, 2000, 1)


def test_the_report_says_when_two_rules_cannot_be_compared():
    data = random_market(52)
    plan = spec(
        sensitivity={},
        strategy={"key": "ma_timing", "params": {"lookback_months": 6}},
        rivals=[
            {"name": "Same rule", "key": "ma_timing", "params": {"lookback_months": 6}},
            {"name": "Price only", "key": "ma_timing", "params": {"lookback_months": 6, "signal_price": "price"}},
        ],
    )
    same, near = analyse(plan, data).payload["inference"]["rivals"]
    assert same["months_that_differ"] == 0 and same["p_value"] == 1.0
    assert 0 < near["months_that_differ"] < 12
    assert near["p_value"] is None and near["low"] is None and near["high"] is None


def test_every_payload_version_has_a_place_in_the_order():
    assert not _older(PAYLOAD_VERSION, "1.0") and _older("1.0", PAYLOAD_VERSION)


def test_an_equal_open_is_not_a_new_low():
    data = random_market(53, last=date(2000, 2, 29))
    opens = np.full(data.close.shape, 50.0)
    level = replace(data, open=opens, close=opens - 1, split=0 * opens + 1)
    targets = STRATEGIES["opening_low"].decide(level, {"sessions": 5, "low_rule": "prior_opens"})
    assert (targets[4:] == 0).all()
    lower = opens.copy()
    lower[10] = 49.99
    targets = STRATEGIES["opening_low"].decide(replace(level, open=lower), {"sessions": 5, "low_rule": "prior_opens"})
    assert np.flatnonzero(targets[:, 0] == 1).tolist() == [10]


def test_overnight_exits_happen_on_every_day_including_the_last():
    data = small(54, last=date(2000, 6, 30))
    definition = STRATEGIES["down_streak"]
    params = definition.normalise({"length": 1})
    execution = Execution(fill="same_close", hold="overnight", half_spread_bps=5, slippage_bps=5)
    for rows in range(20, 60):
        part = data.head(rows)
        left = run_vector(part, definition.decide(part, params), execution, 1)
        right = run_event(part, definition.decide, params, execution, 1)
        assert np.abs(left.equity / right.equity - 1).max() < 1e-12
        assert np.array_equal(left.weights > 0, right.weights > 0)


def test_buy_and_hold_keeps_its_shares_when_the_strategy_only_holds_overnight():
    data = small(55)
    rule = {"key": "down_streak", "params": {}}
    costs = {"half_spread_bps": 0.5, "slippage_bps": 0.5, "fill": "same_close"}
    night = analyse(spec(strategy=rule, sensitivity={}, execution={**costs, "hold": "overnight"}), data)
    usual = analyse(spec(strategy=rule, sensitivity={}, execution=costs), data)
    assert night.payload["metrics"]["buy_and_hold"] == usual.payload["metrics"]["buy_and_hold"]
    assert night.payload["metrics"]["strategy"] != usual.payload["metrics"]["strategy"]


def old_copy(lab, target):
    lab["con"].commit()
    lab["con"].execute("PRAGMA wal_checkpoint(TRUNCATE)")
    old = Paths(target)
    shutil.copytree(lab["paths"].root, old.root, ignore=shutil.ignore_patterns(target.name, "*.lock"))
    return old


def test_an_earlier_copy_in_an_older_format_still_changes_nothing(seeded_lab, tmp_path, monkeypatch):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    old = old_copy(seeded_lab, tmp_path / "old")
    run(con, paths, register(con, paths, spec(sensitivity={}), today="2015-06-01")["id"])
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    def upgrading(path):
        opened = connect(path)
        if ".incoming" in str(path):
            log_event(opened, "schema_upgraded", "database", {})
            opened.commit()
        return opened

    monkeypatch.setattr(history, "connect", upgrading)
    done = use_history(paths, old.root)
    assert done["previous"] is None
    twin = connect(paths.db)
    assert twin.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 1
    twin.close()


def test_taking_over_a_history_survives_reviews_of_runs_it_does_not_have(seeded_lab, tmp_path):
    con, paths = seeded_lab["con"], seeded_lab["paths"]
    old = old_copy(seeded_lab, tmp_path / "old")
    twin = connect(old.db)
    submit(twin, batch(idea("mine", family="momentum")))
    twin.close()
    run_id = run(con, paths, register(con, paths, spec(sensitivity={}), today="2015-06-01")["id"])
    digest = con.execute("SELECT result_sha256 FROM runs").fetchone()[0]
    review = {
        "schema_version": "1.0", "reviewer": "codex", "run_id": run_id, "result_sha256": digest, "verdict": "approve",
        "reproduced": True, "summary": "s", "findings": [{"severity": "note", "category": "code", "statement": "s", "evidence": "e"}],
    }
    (paths.reviews / "review.json").write_text(json.dumps(review))
    assert ingest_reviews(con, paths)[0]["accepted"]
    key = con.execute("SELECT payload_sha256 FROM reviews").fetchone()[0]
    paths.audits.mkdir(exist_ok=True)
    (paths.audits / "responses.json").write_text(
        json.dumps([{"review_sha256": key, "position": 1, "decision": "fixed", "response": "Fixed later"}])
    )
    con.commit()
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    done = use_history(paths, old.root)
    assert done["set_aside"] == [run_id]
    twin = connect(paths.db)
    assert integrity_problems(twin) == [] and twin.execute("SELECT COUNT(*) FROM reviews").fetchone()[0] == 0
    twin.close()
