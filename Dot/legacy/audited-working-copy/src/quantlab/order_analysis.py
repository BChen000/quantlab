from __future__ import annotations

from dataclasses import replace
from typing import Any

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from .data.market import MarketData
from .data.minutes import MinuteData
from .engine.audit import audit_lookahead, reconcile
from .engine.orders import Liquidity, OrderRun, Tape, daily_tape, minute_tape, run_orders
from .engine.orders_check import run_orders_slowly
from .engine.participation import VolumeAudit, volume_limit
from .engine.session import SessionRun, run_sessions, session_table
from .engine.session_check import run_sessions_slowly
from .engine.types import BacktestResult, Execution
from .engine.vector import run_vector
from .event_study import event_study
from .stats.bootstrap import choose_block, paired_bootstrap
from .stats.metrics import sharpe, summarize
from .stats.multiple import best_sharpe_test
from .stats.regimes import regime_table
from .stats.sharpe_test import deflated_sharpe, power_analysis, sharpe_difference_test
from .stats.trades import trade_dependence
from .strategies.registry import get_strategy

SHIFTS = 199
RULE_FIELDS = (
    "half_spread_bps",
    "impact_coefficient",
    "max_participation",
    "latency_bars",
    "max_wait_bars",
    "flow_bars",
    "trailing_days",
    "fill_price",
    "minimum_order",
    "rebalance_band",
)


def rules_from(spec: dict[str, Any], **changes: Any) -> Liquidity:
    given = {**spec["liquidity"], **changes}
    multiplier = given.pop("fee_multiplier", 1.0)
    tiers = tuple((floor, bps * multiplier) for floor, bps in given["fee_tiers"])
    return Liquidity(fee_tiers=tiers, **{k: given[k] for k in RULE_FIELDS if k in given})


class Desk:
    def __init__(self, spec: dict[str, Any], data: MarketData, minutes: MinuteData | None) -> None:
        self.spec = spec
        self.minutes = minutes
        self.versions = {
            "bills": replace(data, idle_growth=None),
            "none": replace(data, idle_growth=np.ones(data.rows)),
        }
        self.idle = spec["liquidity"]["idle_cash"]
        self.capital = float(spec["execution"].get("initial_capital", 100_000.0))
        self.constant = spec["liquidity"]["capital_mode"] == "constant"
        self.start = 0
        self.audit = VolumeAudit()
        self._limits: dict[tuple, np.ndarray | None] = {}
        self._tapes: dict[tuple, Tape] = {}
        self._targets: dict[str, np.ndarray] = {}

    @property
    def data(self) -> MarketData:
        return self.versions[self.idle]

    def tape(self, rules: Liquidity) -> Tape:
        key = (rules.flow_bars, rules.trailing_days, rules.fill_price)
        if key not in self._tapes:
            data = self.versions["bills"]
            self._tapes[key] = daily_tape(data, rules) if self.minutes is None else minute_tape(data, self.minutes, rules)
        return self._tapes[key]

    def checked(self, run: OrderRun | SessionRun, rules: Liquidity) -> OrderRun | SessionRun:
        key = (rules.max_participation, rules.flow_bars, rules.trailing_days)
        if key not in self._limits:
            self._limits[key] = volume_limit(self.versions["bills"], self.minutes, rules)
        run.volume_use = self.audit.check([record[-1] for record in run.fills], self._limits[key])
        return run

    def targets(self, key: str, params: dict[str, Any]) -> np.ndarray:
        name = repr((key, sorted(params.items(), key=lambda kv: kv[0])))
        if name not in self._targets:
            self._targets[name] = get_strategy(key).decide(self.versions["bills"], params)
        return self._targets[name]

    def trade(
        self,
        key: str,
        params: dict[str, Any],
        rules: Liquidity | None = None,
        capital: float | None = None,
        constant: bool | None = None,
        idle: str | None = None,
        start: int | None = None,
        keep: bool = False,
        offsets: np.ndarray | None = None,
    ) -> OrderRun | SessionRun:
        rules = rules or rules_from(self.spec)
        data = self.versions[idle or self.idle]
        capital = self.capital if capital is None else float(capital)
        constant = self.constant if constant is None else constant
        start = self.start if start is None else start
        if get_strategy(key).decides == "session":
            traded = run_sessions(data, self.minutes, self.tape(rules), params, rules, start, capital, constant, offsets)
        else:
            traded = run_orders(data, self.tape(rules), self.targets(key, params), rules, start, capital, constant, keep)
        return self.checked(traded, rules)

    def follow(self, targets: np.ndarray, start: int | None = None, **options: Any) -> OrderRun:
        rules = options.pop("rules", None) or rules_from(self.spec)
        data = self.versions[options.pop("idle", None) or self.idle]
        capital = options.pop("capital", None) or self.capital
        constant = options.pop("constant", None)
        followed = run_orders(
            data,
            self.tape(rules),
            targets,
            rules,
            self.start if start is None else start,
            float(capital),
            self.constant if constant is None else constant,
            options.pop("keep", False),
        )
        return self.checked(followed, rules)

    def hold(self, start: int | None = None, weight: float = 1.0, **options: Any) -> OrderRun:
        begin = self.start if start is None else start
        targets = np.full(self.data.close.shape, np.nan)
        if weight < 1.0:
            targets = get_strategy("fixed_mix").decide(self.data, {"weights": [weight], "offset_days": 0})
        targets[begin] = weight
        return self.follow(targets, begin, **options)


def _daily_row(data: MarketData, minutes: MinuteData, day: int) -> tuple[float, float, float, float, float]:
    first = minutes.bar_of_day(data.dates[day])
    span = slice(first, first + 1440)
    return (
        float(minutes.open[first + 5]),
        float(minutes.high[span].max()),
        float(minutes.low[span].min()),
        float(minutes.close[first + 1439]),
        float(minutes.volume[span].sum()),
    )


def _poisoned(data: MarketData, minutes: MinuteData, bar: int, rng: np.random.Generator) -> tuple[MarketData, MinuteData]:
    noise = np.exp(np.cumsum(rng.normal(0, 0.002, minutes.size - bar)))
    blocks = {}
    for name in ("open", "high", "low", "close"):
        values = getattr(minutes, name).copy()
        values[bar:] *= noise
        blocks[name] = values
    volume = minutes.volume.copy()
    later = volume[bar:]
    usual = float(later.mean())
    fresh = np.where(later > 0, later * rng.uniform(0.2, 3.0, len(later)), rng.exponential(usual, len(later)))
    volume[bar:] = np.round(np.where(rng.random(len(later)) < 0.1, 0.0, fresh), 8)
    changed = replace(minutes, volume=volume, **blocks)
    day = int(np.searchsorted(data.dates, np.datetime64(minutes.first + bar, "m").astype("datetime64[D]")))
    rows = np.array([_daily_row(data, changed, d) for d in range(day, data.rows)])
    fresh = {n: getattr(data, n).copy() for n in ("open", "high", "low", "close", "volume")}
    for column, name in enumerate(("open", "high", "low", "close", "volume")):
        fresh[name][day:, 0] = rows[:, column]
    return replace(data, **fresh), changed


def _seen_fills(run: OrderRun | SessionRun, bar: int) -> list[tuple[int, float, float]]:
    out = []
    for record in run.fills:
        fill = record[-1]
        early = fill.bars < bar
        out += list(zip(fill.bars[early].tolist(), fill.quantity[early].tolist(), fill.price[early].tolist()))
    return out


def _audit_bars(
    run: OrderRun | SessionRun, tape: Tape, start: int, rng: np.random.Generator, cuts: int, wait: int
) -> list[int]:
    low = int(tape.first_bar[start + 1])
    chosen = rng.integers(low + 1, int(tape.first_bar[-1]) - 1, size=cuts).tolist()
    if isinstance(run, SessionRun) and run.trades:
        final = int(tape.first_bar[-1]) - 1
        for number in rng.integers(0, len(run.trades), size=cuts).tolist():
            begun = run.trades[number]["first_fill"]
            chosen.append(int(rng.integers(begun + 1, min(begun + wait + 1, final) + 1)))
    return sorted(set(chosen))


def audit_fills(desk: Desk, key: str, params: dict[str, Any], seed: int, cuts: int = 6) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    whole = desk.trade(key, params, keep=True)
    data = desk.versions["bills"]
    tape = desk.tape(rules_from(desk.spec))
    failures, checked = [], 0
    bars = _audit_bars(whole, tape, desk.start, rng, cuts, int(params.get("entry_wait", 0)))
    for bar in bars:
        if desk.minutes is None:
            fresh = {n: getattr(data, n).copy() for n in ("open", "high", "low", "close", "volume")}
            noise = np.exp(np.cumsum(rng.normal(0, 0.02, data.rows - bar)))[:, None]
            for name in ("high", "low", "close"):
                fresh[name][bar:] *= noise
            fresh["open"][bar + 1 :] *= noise[1:]
            fresh["volume"][bar:] *= rng.uniform(0.2, 3.0, (data.rows - bar, 1))
            fresh["volume"][bar] = 0.0
            changed, minutes, seen = replace(data, **fresh), None, bar + 1
        else:
            changed, minutes = _poisoned(data, desk.minutes, bar, rng)
            seen = bar
        other = Desk(desk.spec, changed, minutes)
        other.start = desk.start
        again = other.trade(key, params, keep=True)
        mine = _seen_fills(whole, seen)
        checked += len(mine)
        if mine != _seen_fills(again, seen):
            failures.append(bar)
    return {"passed": not failures, "cuts": len(bars), "earlier_fills_compared": checked}


def _reconcile(desk: Desk, key: str, params: dict[str, Any], run: OrderRun | SessionRun) -> dict[str, Any]:
    rules = rules_from(desk.spec)
    if get_strategy(key).decides == "session":
        slow = run_sessions_slowly(
            desk.data, desk.minutes, desk.tape(rules), params, rules, desk.start, desk.capital, desk.constant
        )
    else:
        slow = run_orders_slowly(
            desk.data, desk.tape(rules), desk.targets(key, params), rules, desk.start, desk.capital, desk.constant
        )
    return reconcile(run.result.equity, slow)


def _bps(run: OrderRun | SessionRun) -> dict[str, float | None]:
    moved = run.totals["notional"]
    return {k: (v / moved * 1e4 if moved else None) for k, v in run.totals.items() if k != "notional"}


def _move_before_costs(run: SessionRun, half: float) -> float | None:
    sums: dict[int, list[float]] = {}
    for number, kind, fill in run.fills:
        if not len(fill.bars):
            continue
        side = 1 if kind == "entry" else -1
        cost = 0.0 if kind == "target" else half + fill.concession
        base = fill.price / (1 + side * cost)
        entry = sums.setdefault(number, [0.0, 0.0, 0.0, 0.0])
        entry[0 if side > 0 else 2] += float((base * fill.quantity).sum())
        entry[1 if side > 0 else 3] += fill.total
    moves = [np.log((v[2] / v[3]) / (v[0] / v[1])) for n, v in sums.items() if run.trades[n]["closed"] and v[3] > 0]
    return float(np.mean(moves) * 1e4) if moves else None


def execution_summary(run: OrderRun | SessionRun) -> dict[str, Any]:
    if isinstance(run, SessionRun):
        trades = run.trades
        completed = [t for t in trades if t["closed"]]
        filled = [t["filled_share"] for t in trades]
        ways = [t["how"] for t in trades]
        stops = [t for t in trades if t["how"] == "stop"]
        waits = np.array([t["exit"] - t["stop_bar"] for t in stops])
        half = run.half_spread
        return {
            "kind": "session trades",
            **run.counts,
            "trades": len(trades),
            "median_filled_share": float(np.median(filled)) if filled else None,
            "trades_fully_filled": float(np.mean(np.array(filled) > 0.999)) if filled else None,
            "exits": {name: ways.count(name) for name in ("target", "stop", "session end", "still open")},
            "median_minutes_held": float(np.median([t["exit"] - t["first_fill"] for t in trades])) if trades else None,
            "stops_not_finished_in_their_minute": float((waits > 0).mean()) if stops else None,
            "average_minutes_to_finish_a_stop": float(waits.mean()) if stops else None,
            "buying_cancelled_by": {name: sum(t["entry_cancelled_by"] == name for t in trades) for name in ("stop", "target")},
            "average_net_return_bps": float(np.mean([_trade_net(t) for t in completed]) * 1e4) if completed else None,
            "average_price_move_bps": _move_before_costs(run, half) if trades else None,
            "volume_use": run.volume_use,
            "cost_bps_of_traded_value": _bps(run),
        }
    orders = run.orders
    waits = [o["last_fill"] - o["first_bar"] for o in orders if o["last_fill"] is not None]
    shares = [o["share_of_average_day"] for o in orders if o["share_of_average_day"] is not None]
    fresh = [o for o in orders if not o["continues"]]
    return {
        "kind": "daily orders",
        "orders": len(orders),
        "changes_of_position": len(fresh),
        "orders_filled_the_same_day": float(np.mean([o["complete"] for o in orders])) if orders else None,
        "changes_filled_the_same_day": float(np.mean([o["complete"] for o in fresh])) if fresh else None,
        "orders_without_any_fill": sum(o["last_fill"] is None for o in orders),
        "median_minutes_to_last_fill": float(np.median(waits)) if waits else None,
        "largest_order_as_share_of_average_day": max(shares) if shares else None,
        "volume_use": run.volume_use,
        "cost_bps_of_traded_value": _bps(run),
    }


def _whole(result: BacktestResult, complete: bool) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    months, total, cash = result.monthly()
    return (months, total, cash) if complete else (months[:-1], total[:-1], cash[:-1])


def _row(label: dict[str, Any], run: BacktestResult, base: BacktestResult, periods: float) -> dict[str, Any]:
    mine, other = summarize(run, periods), summarize(base, periods)
    return {
        **label,
        **{k: mine[k] for k in ("cagr", "sharpe", "max_drawdown", "average_exposure", "cost_drag_per_year")},
        "buy_and_hold_cagr": other["cagr"],
        "buy_and_hold_sharpe": other["sharpe"],
        "sharpe_difference": mine["sharpe"] - other["sharpe"],
        "cagr_difference": mine["cagr"] - other["cagr"],
    }


def event_verdict(test: dict[str, Any], days: int) -> dict[str, str]:
    code = "supported" if test["low"] > 0 else "contradicted" if test["high"] < 0 else "inconclusive"
    text = {
        "supported": f"Over the next {days} days prices went further in the direction of the crossing than after a failed approach, by more than chance explains.",
        "contradicted": f"Over the next {days} days prices went less far in the direction of the crossing than after a failed approach, by more than chance explains.",
        "inconclusive": f"The {days} days after a crossing and after a failed approach differ by no more than chance explains.",
    }
    return {"code": code, "text": text[code]}


def _capacity(desk: Desk, key: str, params: dict[str, Any], sizes: list[float], periods: float) -> dict[str, Any]:
    rows = []
    for size in sizes:
        run = desk.trade(key, params, capital=size, constant=True, keep=True)
        base = desk.hold(capital=size, constant=True)
        summary = execution_summary(run)
        rows.append(
            {
                "capital": float(size),
                **{k: v for k, v in _row({}, run.result, base.result, periods).items()},
                "costs": summary["cost_bps_of_traded_value"],
                "filled": summary.get("changes_filled_the_same_day", summary.get("median_filled_share")),
            }
        )
    return {"rows": rows, "reference_size": rows[0]["capital"], **capacity_limit(rows)}


def capacity_limit(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if rows[0]["sharpe"] <= 0:
        return {"largest_workable_size": None, "limit": "it earns less than cash even at the smallest size"}
    largest, limit = None, "larger sizes were not tested"
    for row in rows:
        if rows[0]["cagr"] - row["cagr"] > 0.01:
            limit = "the next size costs more than 1 point of return a year"
            break
        if row["filled"] is None or row["filled"] < 0.5:
            limit = "at the next size most orders are not filled the same day"
            break
        largest = row["capital"]
    return {"largest_workable_size": largest, "limit": limit}


def average_exposure(result: BacktestResult) -> float:
    return float(result.exposure[1:].sum(axis=1).mean())


def exposure_matched(desk: Desk, strategy: BacktestResult, tolerance: float = 1e-4) -> tuple[BacktestResult, dict[str, Any]]:
    target = average_exposure(strategy)
    if not 0.0 <= target <= 1.0 + 1e-10:
        raise ValueError("Exposure outside long-only bounds.")
    target = min(target, 1.0)
    low, high = 0.0, 1.0
    best: tuple[float, float, BacktestResult] | None = None
    weight = target
    for _ in range(18):
        run = desk.hold(weight=weight).result
        if not np.array_equal(run.dates, strategy.dates):
            raise ValueError("Exposure comparison windows differ.")
        error = average_exposure(run) - target
        if best is None or abs(error) < abs(best[0]):
            best = error, weight, run
        if abs(error) <= tolerance:
            break
        if error > 0:
            high = weight
        else:
            low = weight
        weight = (low + high) / 2
    error, weight, run = best
    return run, {
        "kind": "full-sample descriptive; not a prospective or tradable allocation",
        "exposure_basis": "minute-opening inventory at opening NAV" if desk.minutes is not None else "daily closing inventory at closing NAV",
        "target_weight": weight,
        "strategy_average_exposure": target,
        "comparator_average_exposure": average_exposure(run),
        "match_error": error,
        "absolute_tolerance": tolerance,
        "matched_within_tolerance": abs(error) <= tolerance,
        "costs_included": True,
    }


def _shift_test(desk: Desk, targets: np.ndarray, periods: float, observed: float) -> dict[str, Any] | None:
    start = desk.start
    held = targets[start:-1, 0]
    if np.isnan(held).any() or not np.isin(held, (0.0, 1.0)).all():
        return None
    size = len(held)
    moves = np.unique(np.linspace(1, size - 1, SHIFTS).round().astype(int))
    values = []
    for move in moves:
        moved = targets.copy()
        moved[start:-1, 0] = np.roll(held, move)
        values.append(sharpe(desk.follow(moved).result.excess_returns, periods))
    better = int((np.array(values) >= observed - 1e-12).sum())
    return {
        "basis": "daily returns",
        "observed_sharpe": observed,
        "average_sharpe_of_shifted_signals": float(np.mean(values)),
        "shifts": int(len(moves)),
        "tail": "greater",
        "p_value": (better + 1) / (len(moves) + 1),
    }


def _trade_net(trade: dict[str, Any]) -> float:
    return (trade["received"] - trade["spent"] - trade["fees"]) / trade["spent"]


def clock_price_diagnostic(run: SessionRun, desk: Desk) -> dict[str, Any] | None:
    trades = [t for t in run.trades if t["closed"]]
    if len(trades) < 20:
        return None
    params = desk.spec["strategy"]["params"]
    table = session_table(desk.versions["bills"], desk.minutes, params.get("session", "utc"), desk.start)
    place = {int(b): n for n, b in enumerate(table.open)}
    price = np.log(desk.minutes.average)
    rows = np.array([place[t["session_open"]] for t in trades])
    enter = np.array([t["first_fill"] - t["session_open"] for t in trades])
    leave = np.array([t["exit"] - t["session_open"] for t in trades])
    opens, size, last = table.open, len(table.open), desk.minutes.size - 1
    means = np.empty(size)
    for move in range(size):
        base = opens[(rows + move) % size]
        means[move] = (price[np.minimum(base + leave, last)] - price[np.minimum(base + enter, last)]).mean()
    return {
        "question": "price change between the first and last minute of each trade, and between the same clock times on other days",
        "limits": "no costs, no sizes; the exit time was set by what happened after the entry, so this is not a test of the rule",
        "trades": len(trades),
        "average_move_bps": float(means[0] * 1e4),
        "average_move_on_other_days_bps": float(means[1:].mean() * 1e4),
        "shifts": int(size - 1),
        "tail": "greater",
        "p_value": float((means >= means[0] - 1e-15).sum() / size),
    }


def _closed_returns(run: SessionRun, place: dict[int, int]) -> dict[int, float]:
    return {place[t["session_open"]]: _trade_net(t) for t in run.trades if t["closed"]}


def _shift_outcome(run: SessionRun, place: dict[int, int], scheduled: np.ndarray, move: int) -> dict[str, Any]:
    outcomes = {place[row["session_open"]]: row for row in run.session_outcomes}
    reasons: dict[str, list[int]] = {}
    for n, row in outcomes.items():
        for reason in set(row["reasons"]):
            reasons.setdefault(reason, []).append(n)
    return {
        "shift": move,
        "scheduled_sessions": np.flatnonzero(scheduled >= 0).tolist(),
        "eligible_sessions": [n for n, row in outcomes.items() if row["eligible"]],
        "attempted_sessions": [n for n, row in outcomes.items() if row["attempts"]],
        "entry_attempts": sum(row["attempts"] for row in outcomes.values()),
        "entered_sessions": [n for n, row in outcomes.items() if row["entered"]],
        "positions_entered": sum(row["entered"] for row in outcomes.values()),
        "missed_scheduled_sessions": [int(n) for n in np.flatnonzero(scheduled >= 0) if not outcomes.get(n, {}).get("entered", 0)],
        "completed_sessions": [n for n, row in outcomes.items() if row["completed"]],
        "completed_trades": sum(row["completed"] for row in outcomes.values()),
        "residual_inventory": [{"session": n, "quantity": row["residual_quantity"]} for n, row in outcomes.items() if row["residual_quantity"] > 0],
        "reasons": reasons,
    }


def clock_control(run: SessionRun, desk: Desk, key: str, params: dict[str, Any], shifts: int) -> dict[str, Any]:
    if params["max_entries"] != 1 or params["entry"] != "close_confirm" or params["filter"] != "none":
        raise ValueError("The clock control covers one confirmed entry a session without a filter.")
    table = session_table(desk.data, desk.minutes, params["session"], desk.start)
    first: dict[int, int] = {}
    span, length = desk.minutes, int(params["range_minutes"])
    for number, begin in enumerate(table.open.tolist()):
        cut = slice(begin + length, int(table.cutoff[number]))
        top = span.high[begin : begin + length].max()
        fired = (span.close[cut] > top) & (span.open[cut] <= top) & (span.volume[cut] > 0)
        if fired.any():
            first[number] = length + int(fired.argmax())
    place = {int(begin): number for number, begin in enumerate(table.open)}
    first.update({place[t["session_open"]]: t["signal"] - t["session_open"] for t in run.trades})
    offsets = np.array([first.get(n, -1) for n in range(len(table.open))])
    original = _closed_returns(run, place)
    moves = np.unique(np.linspace(1, len(offsets) - 1, shifts).round().astype(int)).tolist() if len(offsets) > 1 else []
    audit, values, paired_diffs, counts = [], [], [], []
    for move in [0, *moves]:
        scheduled = np.roll(offsets, move)
        other = run_sessions_at(desk, key, params, scheduled)
        if move == 0 and [(t["signal"], t["received"]) for t in other.trades] != [(t["signal"], t["received"]) for t in run.trades]:
            raise RuntimeError("The clock control does not start from the trades of the run.")
        current = original if move == 0 else _closed_returns(other, place)
        metadata = _shift_outcome(run if move == 0 else other, place, scheduled, move)
        pairs = [(n, (n + move) % len(offsets)) for n in sorted(original) if (n + move) % len(offsets) in current]
        differences = [original[left] - current[right] for left, right in pairs]
        paired = float(np.mean(differences)) if pairs else None
        raw = float(np.mean(list(current.values()))) if current else None
        values.append(raw)
        counts.append(len(current))
        paired_diffs.append(paired)
        metadata.update({
            "raw_mean_net_return_bps": raw * 1e4 if raw is not None else None,
            "paired_completed_trades": len(pairs),
            "paired_original_sessions": [left for left, _ in pairs],
            "paired_shift_sessions": [right for _, right in pairs],
            "paired_difference_bps": paired * 1e4 if paired is not None else None,
        })
        audit.append(metadata)
    valid = bool(moves) and all(value is not None for value in paired_diffs)
    p = (1 + sum(value <= 1e-15 for value in paired_diffs[1:])) / len(paired_diffs) if valid else None
    raw_shift_means = [value for value in values[1:] if value is not None]
    return {
        "question": "net return of a completed trade against the same rule bought at the same clock times on other days, with that day's own stop and target",
        "average_net_return_bps": values[0] * 1e4 if values[0] is not None else None,
        "average_on_other_days_bps": float(np.mean(raw_shift_means) * 1e4) if raw_shift_means else None,
        "trades": counts[0],
        "average_trades_on_other_days": float(np.mean(counts[1:])) if moves else None,
        "average_paired_difference_bps": float(np.mean([x for x in paired_diffs[1:] if x is not None]) * 1e4) if any(x is not None for x in paired_diffs[1:]) else None,
        "comparison": "paired closed positions by rotated source session; raw means are descriptive",
        "p_value_reason": None if valid else "a registered shift has no completed pair (or no nonzero shifts); no shifts dropped",
        "starts_from_the_run": True,
        "shifts": len(moves),
        "tail": "greater",
        "p_value": p,
        "session_dates": [str(desk.data.dates[i]) for i in table.day],
        "shift_outcomes": audit,
    }


def run_sessions_at(desk: Desk, key: str, params: dict[str, Any], offsets: np.ndarray) -> SessionRun:
    return desk.trade(key, params, offsets=offsets)


def funding(run: SessionRun) -> dict[str, float]:
    order = sorted(run.trades, key=lambda t: t["exit"])
    net = np.array([t["received"] - t["spent"] - t["fees"] for t in order])
    path = np.concatenate(([0.0], np.cumsum(net)))
    return {
        "net_result_dollars": float(path[-1]),
        "most_money_added_dollars": float(max(-path.min(), 0.0)),
        "money_traded_one_way_dollars": float(sum(t["spent"] for t in order)),
    }


def _placebo(desk: Desk, plan: dict[str, Any], params: dict[str, Any], observed: float, periods: float) -> dict[str, Any]:
    values = []
    definition = get_strategy(plan["key"])
    for value in plan["values"]:
        run = desk.trade(plan["key"], definition.normalise({**params, plan["param"]: value}))
        values.append(sharpe(run.result.excess_returns, periods))
    better = int((np.array(values) >= observed - 1e-12).sum())
    return {
        "name": plan["name"],
        "observed_sharpe": observed,
        "average_sharpe": float(np.mean(values)),
        "highest_sharpe": float(np.max(values)),
        "versions": len(values),
        "tail": "greater",
        "p_value": (better + 1) / (len(values) + 1),
    }


def analyse_orders(spec: dict[str, Any], data: MarketData, minutes: MinuteData | None) -> Any:
    from .analysis import (
        MINIMUM_MONTHS,
        PAYLOAD_VERSION,
        PORTFOLIOS,
        Analysis,
        _calendar_years,
        _subperiods,
        first_decision,
        plain_sharpe,
        verdict_for,
    )

    definition = get_strategy(spec["strategy"]["key"])
    key, params = definition.key, definition.normalise(spec["strategy"]["params"])
    if spec["window"]["end"] is not None:
        data = data.head(int(np.searchsorted(data.dates, np.datetime64(spec["window"]["end"]), side="right")))
    session = definition.decides == "session"
    if session and minutes is None:
        raise ValueError("Opening-range rules need minute prices.")
    if minutes is not None:
        minutes = minutes.between(data.dates[0], data.dates[-1])
    desk = Desk(spec, data, minutes)
    inference, sensitivity = spec["inference"], spec["sensitivity"]
    alpha, seed, reps = inference["alpha"], inference["seed"], inference["reps"]
    periods = data.periods_per_year
    needed = rules_from(spec).trailing_days + 1
    if data.rows <= needed:
        raise ValueError("Not enough history to estimate market impact.")
    earliest = max(spec["window"]["start"] or "0000-00-00", str(data.dates[needed]))
    if session:
        desk.start = int(np.searchsorted(data.dates, np.datetime64(earliest)))
        lookahead = {"passed": True, "truncation_points_checked": 0, "truncation_failures": [], "future_noise_changes_past_decisions": False}
    else:
        desk.start = first_decision(desk.targets(key, params), data.dates, earliest)
        lookahead = audit_lookahead(desk.versions["bills"], definition.decide, params, seed=seed)
    if not lookahead["passed"]:
        raise RuntimeError("The strategy uses information from the future.")
    start = desk.start
    complete = bool(data.is_month_end[-1])
    main = desk.trade(key, params, keep=True)
    engines = _reconcile(desk, key, params, main)
    if not engines["passed"]:
        raise RuntimeError("The two order engines disagree.")
    fills_audit = audit_fills(desk, key, params, seed)
    if not fills_audit["passed"]:
        raise RuntimeError("Earlier fills change when later prices change.")

    strategy = main.result
    holding = desk.hold(keep=True)
    hold = holding.result
    exposure = average_exposure(strategy)
    even, match = exposure_matched(desk, strategy)
    goal = float(strategy.returns.std(ddof=1))

    def gap(weight: float) -> float:
        return float(desk.hold(weight=weight).result.returns.std(ddof=1)) - goal

    lo, hi = gap(0.0), gap(1.0)
    calm = 1.0 if hi <= 0 else 0.0 if lo >= 0 else float(brentq(gap, 0.0, 1.0, xtol=1e-6))
    portfolios = dict(zip(PORTFOLIOS, (strategy, hold, even, desk.hold(weight=calm).result)))
    metrics = {
        name: summarize(run, periods, None if name == "buy_and_hold" else hold) for name, run in portfolios.items()
    }

    months, _, cash = _whole(strategy, complete)
    if len(months) < MINIMUM_MONTHS:
        raise ValueError(f"Only {len(months)} whole months; at least {MINIMUM_MONTHS} are needed.")
    monthly = {name: _whole(run, complete)[1] for name, run in portfolios.items()}
    excess = {name: values - cash for name, values in monthly.items()}
    rivals = []
    for item in spec.get("rivals", []):
        other = get_strategy(item["key"])
        chosen = other.normalise(item["params"])
        if other.decides != "session" and np.isnan(desk.targets(other.key, chosen)[start]).any():
            raise ValueError(f"{item['name']} makes no decision on the first day of the test.")
        rivals.append((item["name"], other, chosen, desk.trade(other.key, chosen, keep=True)))
    against_rival = inference["primary_metric"] == "sharpe_difference_vs_first_rival"
    if against_rival and not rivals:
        raise ValueError("This main test needs a rival.")
    if against_rival:
        base_name = rivals[0][0]
        yardstick = _whole(rivals[0][3].result, complete)[1] - cash
    else:
        base_name, yardstick = "buy and hold", excess["buy_and_hold"]
    block = choose_block(
        np.column_stack((excess["strategy"], yardstick, excess["strategy"] - yardstick)),
        inference["minimum_block_months"],
    )
    whole_block = int(round(block))

    def compare(left: np.ndarray, right: np.ndarray, length: int, offset: int) -> dict[str, Any]:
        return sharpe_difference_test(left, right, 12, length, reps, seed + offset, alpha)

    study = event_study(spec, data, params, start, minutes) if "events" in spec else None
    against_events = inference["primary_metric"] == "event_return_difference"
    primary = study["primary"] if against_events else compare(excess["strategy"], yardstick, whole_block, 0)
    if against_events:
        base_name = "failed approaches"
    active = excess["strategy"] - exposure * excess["buy_and_hold"]
    results: dict[str, Any] = {
        "primary_test": primary,
        "monthly_sharpe": {name: plain_sharpe(values) for name, values in excess.items()},
        "primary_benchmark": base_name,
        "primary_unit": "return" if against_events else "sharpe",
        "power": power_analysis(primary["standard_error"], len(months) / 12, primary["difference"], alpha),
        "bootstrap": {
            name: paired_bootstrap(monthly["strategy"], monthly[name], cash, 12, reps, block, seed + 1 + n, 1 - alpha)
            for n, name in enumerate(PORTFOLIOS[1:])
        },
        "block_length_check": [
            {"block_months": length, **{k: v for k, v in compare(excess["strategy"], yardstick, length, 0).items() if k in ("p_value", "low", "high")}}
            for length in ([] if against_events else sensitivity.get("blocks_months", []))
        ],
    }
    if study:
        results["event_study"] = {k: v for k, v in study.items() if k != "primary"}
        if against_events:
            results["power"] = {
                k: results["power"][k] for k in ("smallest_detectable_difference", "years_available")
            }
    if session:
        moves = clock_price_diagnostic(main, desk)
        if moves:
            results["clock_price_diagnostic"] = moves
        if "clock_control" in spec:
            results["clock_control"] = clock_control(main, desk, key, params, spec["clock_control"]["shifts"])
        results["timing_tests_omitted"] = "signal shifts do not apply to trades inside the day"
    else:
        shifted = _shift_test(desk, desk.targets(key, params), periods, metrics["strategy"]["sharpe"])
        if shifted:
            results["signal_shift_test"] = shifted
        results["timing_tests_omitted"] = "no simulation here replays this strategy exactly"
    if "placebo" in spec:
        results["placebo"] = _placebo(desk, spec["placebo"], params, metrics["strategy"]["sharpe"], periods)
    if rivals:
        table = []
        for number, (name, other, chosen, run) in enumerate(rivals):
            theirs = _whole(run.result, complete)[1] - cash
            test = primary if against_rival and number == 0 else compare(excess["strategy"], theirs, whole_block, 40 + number)
            figures = summarize(run.result, periods)
            entry = {
                "name": name,
                "key": other.key,
                "params": chosen,
                **{k: figures[k] for k in ("cagr", "sharpe", "max_drawdown", "average_exposure")},
                "monthly_sharpe": plain_sharpe(theirs),
                "sharpe_difference": test["difference"],
                "months_that_differ": int((np.abs(excess["strategy"] - theirs) > 1e-12).sum()),
                **{k: None if "resamples_without_a_difference" in test else test[k] for k in ("low", "high", "p_value")},
                "execution": execution_summary(run),
                "trade_dependence": trade_dependence(run.result, periods),
            }
            if not session and other.decides != "session":
                entry.update(decisions_apart(desk.targets(key, params), desk.targets(other.key, chosen), start))
            table.append(entry)
        results["rivals"] = table

    def trial(rule: dict[str, Any], values: np.ndarray, begin: int, primary_rule: bool, scope: str) -> dict[str, Any]:
        return {
            "params": rule,
            "is_primary": primary_rule,
            "periods": int(len(values)),
            "active_sharpe": sharpe(values, 12),
            "scope": scope,
            "first_decision": str(data.dates[begin]),
        }

    trials = [trial(params, active, start, True, "registered_window")]
    tables: dict[str, Any] = {}
    for name, values in sensitivity.get("rule_params", {}).items():
        versions = [definition.normalise({**params, name: value}) for value in values]
        common = start
        if not session:
            common = max(first_decision(desk.targets(key, v), data.dates, earliest) for v in versions)
        base = desk.hold(start=common).result
        rows, gains = [], []
        base_excess = None
        for value, version in zip(values, versions):
            run = desk.trade(key, version, start=common).result
            rows.append(_row({name: value}, run, base, periods))
            _, total, bills = _whole(run, complete)
            base_excess = _whole(base, complete)[1] - bills
            gains.append(total - bills)
            share = average_exposure(run)
            if version not in [t["params"] for t in trials]:
                trials.append(trial(version, gains[-1] - share * base_excess, common, False, "comparison_window"))
        table = {"rows": rows}
        if len(gains) > 1:
            table["best_of_grid_test"] = best_sharpe_test(np.column_stack(gains), base_excess, reps, block, seed + 20)
        tables[name] = table
    changes = sensitivity.get("liquidity", {})
    for name, values in changes.items():
        rows = []
        for value in values:
            if name == "idle_cash":
                left, right = desk.trade(key, params, idle=value), desk.hold(idle=value)
            elif name == "initial_capital":
                left, right = desk.trade(key, params, capital=value), desk.hold(capital=value)
            else:
                rules = rules_from(spec, **{name: value})
                left, right = desk.trade(key, params, rules=rules), desk.hold(rules=rules)
            rows.append(_row({name: value}, left.result, right.result, periods))
        tables[name] = {"rows": rows}
    if not session:
        tables["fixed_cost_model"] = {"rows": [_fixed_cost_row(spec, desk, key, params, periods)]}

    per_month = np.array([t["active_sharpe"] for t in trials]) / np.sqrt(12)
    results["deflated_active_sharpe"] = {**deflated_sharpe(active, per_month), "active_sharpe_per_year": sharpe(active, 12)}
    payload = {
        "payload_version": PAYLOAD_VERSION,
        "engine": "orders",
        "window": {
            "data_first": str(data.dates[0]),
            "first_decision": str(data.dates[start]),
            "last": str(data.dates[-1]),
            "whole_months_tested": int(len(months)),
        },
        "verdict": event_verdict(primary, study["horizon_days"]) if against_events else verdict_for(primary, base_name),
        "metrics": metrics,
        "benchmark_weights": {"buy_and_hold": 1.0, "exposure_matched": match["target_weight"], "volatility_matched": calm},
        "benchmark_match": match,
        "inference": results,
        "sensitivity": tables,
        "subperiods": _subperiods(portfolios, sensitivity.get("split_dates", []), periods),
        "calendar_years": _calendar_years(portfolios),
        "walk_forward": None,
        "account_check": None,
        "execution": {"strategy": execution_summary(main), "buy_and_hold": execution_summary(holding)},
        "funding": funding(main) if session and desk.constant else None,
        "capacity": _capacity(desk, key, params, spec["capacity"], periods) if spec.get("capacity") else None,
        "trade_dependence": trade_dependence(strategy, periods),
        "regimes": regime_table(data, strategy, hold, start),
        "size_check": {"verified": True, "reason": "orders were limited by traded volume and paid market impact"},
        "checks": {
            "lookahead": lookahead,
            "earlier_fills_ignore_later_prices": fills_audit,
            "one_volume_limit_per_minute": {
                "passed": True,
                "paths_checked": desk.audit.paths,
                "fills_checked": desk.audit.fills,
                "largest_share_of_limit": desk.audit.largest,
            },
            "engines_agree": {k: engines[k] for k in ("passed", "tolerance", "points")},
        },
        "trials": trials,
    }
    if session:
        decisions = [{"date": t["session"], "target": t["spent"] / desk.capital} for t in main.trades]
    else:
        path = desk.targets(key, params)[:, 0]
        decisions = [
            {"date": str(data.dates[r]), "target": float(path[r])} for r in np.flatnonzero(~np.isnan(path)) if r >= start
        ]
    return Analysis(payload, portfolios, decisions, {"engine_gap": engines["largest_relative_gap"]}, _logs(desk, main))


def _fixed_cost_row(spec: dict[str, Any], desk: Desk, key: str, params: dict[str, Any], periods: float) -> dict[str, Any]:
    execution = Execution(**{k: v for k, v in spec["execution"].items() if k != "initial_capital"})
    data = desk.versions["bills"]
    run = run_vector(data, desk.targets(key, params), execution, desk.start)
    once = np.full(data.close.shape, np.nan)
    once[desk.start] = 1.0
    base = run_vector(data, once, execution, desk.start)
    return _row({"fixed_cost_model": execution.half_spread_bps + execution.slippage_bps}, run, base, periods)


def decisions_apart(mine: np.ndarray, theirs: np.ndarray, start: int) -> dict[str, int]:
    left, right = mine[start:], theirs[start:]
    both = ~np.isnan(left).any(axis=1) & ~np.isnan(right).any(axis=1)
    return {"decisions_compared": int(both.sum()), "decisions_that_differ": int((left[both] != right[both]).any(axis=1).sum())}


def _stamp(minutes: MinuteData, bar: int) -> str:
    return str(np.datetime64(int(minutes.first + bar), "m")) + "Z"


def _logs(desk: Desk, run: OrderRun | SessionRun) -> dict[str, pd.DataFrame]:
    data, minutes = desk.data, desk.minutes
    tape = desk.tape(rules_from(desk.spec))

    def when(bar: int) -> str:
        return str(data.dates[bar]) if minutes is None else _stamp(minutes, bar)

    parts = [(r[0], r[1] if len(r) == 3 else "", r[-1]) for r in run.fills if len(r[-1].bars)]
    bars = np.concatenate([f.bars for _, _, f in parts]) if parts else np.empty(0, dtype=np.int64)
    source = data if minutes is None else minutes
    stamps = data.dates[bars].astype(str) if minutes is None else (bars + minutes.first).astype("datetime64[m]").astype(str)
    fills = pd.DataFrame(
        {
            "order": np.concatenate([np.full(len(f.bars), n) for n, _, f in parts]) if parts else bars,
            "kind": np.concatenate([np.full(len(f.bars), k, dtype=object) for _, k, f in parts]) if parts else bars,
            "time": stamps,
            **{n: getattr(source, n).reshape(-1)[bars] for n in ("open", "high", "low", "close", "volume")},
            "recent_volume": tape.recent[bars],
            "quantity": np.concatenate([f.quantity for _, _, f in parts]) if parts else np.empty(0),
            "price": np.concatenate([f.price for _, _, f in parts]) if parts else np.empty(0),
            "impact": np.concatenate([f.concession for _, _, f in parts]) if parts else np.empty(0),
        }
    )
    names = ("signal", "session_open", "first_fill", "last_entry_fill", "stop_bar", "exit", "first_bar", "last_bar", "last_fill")
    listed = []
    for number, item in enumerate(run.trades if isinstance(run, SessionRun) else run.orders):
        shown = {k: when(v) if k in names and v is not None and (minutes is not None or v < data.rows) else v for k, v in item.items()}
        listed.append({"order": number, **shown})
    return {"orders": pd.DataFrame(listed), "fills": fills}
