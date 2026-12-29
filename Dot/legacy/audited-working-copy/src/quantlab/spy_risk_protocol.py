"""SPY-RISK-01 calculation kernel; inputs are explicit, prevalidated arrays only."""
from __future__ import annotations

from dataclasses import dataclass
from math import fsum
from typing import Any, Mapping

import numpy as np


MONTHS = 120
WARMUP = 60
SIGNAL_MONTHS = 12
INITIAL = 100_000.0
COST = .0005
SEED = 26122026
REPS = 10_000


class Ungradable(ValueError):
    pass


@dataclass(frozen=True)
class Dividend:
    id: str
    ex_date: np.datetime64
    amount_per_share: float
    announced_at: np.datetime64
    paid_at: np.datetime64


@dataclass(frozen=True)
class Tape:
    date: np.ndarray
    expected_sessions: np.ndarray
    open: np.ndarray
    close: np.ndarray
    split: np.ndarray
    opens_at: np.ndarray
    closes_at: np.ndarray
    open_available_at: np.ndarray
    close_available_at: np.ndarray
    split_known_at: np.ndarray
    auction_cutoff: np.ndarray
    dividends: tuple[Dividend, ...] = ()

    def validate(self) -> None:
        dates = np.asarray(self.date, dtype="datetime64[D]")
        expected = np.asarray(self.expected_sessions, dtype="datetime64[D]")
        if dates.ndim != 1 or len(dates) < 2 or np.isnat(dates).any() or not np.array_equal(dates, expected):
            raise Ungradable("Missing or misaligned frozen exchange sessions.")
        if (np.diff(dates).astype(int) <= 0).any():
            raise Ungradable("Exchange sessions are not strictly increasing.")
        for name in ("open", "close", "split"):
            x = np.asarray(getattr(self, name), dtype=float)
            if x.shape != dates.shape or not np.isfinite(x).all() or (x <= 0).any():
                raise Ungradable(f"Missing or invalid {name} observations.")
        names = ("opens_at", "closes_at", "open_available_at", "close_available_at", "split_known_at", "auction_cutoff")
        t = {n: np.asarray(getattr(self, n), dtype="datetime64[ns]") for n in names}
        if any(v.shape != dates.shape or np.isnat(v).any() for v in t.values()):
            raise Ungradable("Missing session or price availability timestamps.")
        if ((t["opens_at"].astype("datetime64[D]") != dates).any()
            or (t["closes_at"].astype("datetime64[D]") != dates).any()
            or (t["opens_at"] >= t["closes_at"]).any()
            or (t["closes_at"][:-1] >= t["auction_cutoff"][1:]).any()
            or (t["auction_cutoff"] > t["opens_at"]).any()
            or (t["open_available_at"] < t["opens_at"]).any()
            or (t["close_available_at"] < t["closes_at"]).any()
            or (t["split_known_at"] > t["opens_at"]).any()):
            raise Ungradable("Invalid market clock, availability or split timestamps.")
        ids: set[str] = set()
        for event in self.dividends:
            ex = np.datetime64(event.ex_date, "D")
            i = int(np.searchsorted(dates, ex))
            known = np.datetime64(event.announced_at, "ns")
            paid = np.datetime64(event.paid_at, "ns")
            if (not event.id or event.id in ids or np.isnat(ex) or i == len(dates) or dates[i] != ex
                or np.isnat(known) or np.isnat(paid) or known > t["opens_at"][i] or paid < t["opens_at"][i]
                or not np.isfinite(event.amount_per_share) or event.amount_per_share < 0):
                raise Ungradable("Missing, revised, duplicated or invalid dividend record.")
            ids.add(event.id)

    def month_ends(self) -> np.ndarray:
        months = np.asarray(self.date, dtype="datetime64[M]")
        boundaries = np.flatnonzero(months[1:] != months[:-1])
        if (np.diff(months.astype(int)) > 1).any():
            raise Ungradable("A full calendar month is missing.")
        return boundaries


@dataclass(frozen=True)
class OpenPath:
    dates: np.ndarray
    pre_nav: np.ndarray
    post_nav: np.ndarray
    cash: np.ndarray
    shares: np.ndarray
    receivables: np.ndarray
    traded: np.ndarray
    fees: np.ndarray
    exposure: np.ndarray
    requested: np.ndarray
    initial: float

    @property
    def marks(self) -> np.ndarray:
        return np.column_stack((self.pre_nav, self.post_nav)).ravel()

    @property
    def daily(self) -> np.ndarray:
        denominator = self.post_nav[:-1].copy()
        denominator[0] = self.initial
        return self.post_nav[1:] / denominator - 1

    @property
    def internal_factors(self) -> np.ndarray:
        before = self.pre_nav[1:] / self.post_nav[:-1]
        after = self.post_nav[1:] / self.pre_nav[1:]
        after[-1] = 1.0
        return np.column_stack((before, after))

    @property
    def entry_factor(self) -> float:
        return float(self.post_nav[0] / self.initial)

    @property
    def terminal_factor(self) -> float:
        return float(self.post_nav[-1] / self.pre_nav[-1])


def value_rebalance(investable: float, current: float, target_weight: float, rate: float = COST) -> tuple[float, float, float]:
    if not all(np.isfinite(x) for x in (investable, current, target_weight, rate)):
        raise Ungradable("Non-finite investable balance or allocation.")
    tolerance = 1e-10 * max(1., investable)
    if investable <= 0 or current < -tolerance or current > investable + tolerance or not 0 <= target_weight <= 1 or not 0 <= rate < 1:
        raise Ungradable("Invalid long-only investable balance, allocation or cost.")
    desired = target_weight * investable
    if abs(desired - current) <= tolerance:
        return current, 0.0, 0.0
    if desired > current:
        target = target_weight * (investable + rate * current) / (1 + rate * target_weight)
    else:
        target = target_weight * (investable - rate * current) / (1 - rate * target_weight)
    traded = abs(target - current)
    fee = rate * traded
    if abs(target - target_weight * (investable - fee)) > tolerance:
        raise Ungradable("Opening rebalance does not reconcile.")
    return target, traded, fee


def _signals(tape: Tape, month_ends: np.ndarray, recorded: np.ndarray, stop: int | None = None) -> np.ndarray:
    decisions = np.asarray(recorded, dtype="datetime64[ns]")
    if decisions.shape != month_ends.shape:
        raise Ungradable("Decision timestamps do not align with month-end sessions.")
    outcomes = np.full(len(month_ends), np.nan)
    split = np.asarray(tape.split, dtype=float)
    closes = np.asarray(tape.close, dtype=float)
    for k in range(SIGNAL_MONTHS - 1, len(month_ends) if stop is None else stop):
        day = int(month_ends[k])
        at = decisions[k]
        past = month_ends[k - SIGNAL_MONTHS + 1 : k + 1]
        if (np.isnat(at) or (np.asarray(tape.close_available_at)[past] > at).any()
            or at < np.asarray(tape.closes_at)[day] or at >= np.asarray(tape.auction_cutoff)[day + 1]):
            raise Ungradable(f"Missing or late signal data or decision at {tape.date[day]}.")
        common = np.array([closes[i] / float(np.prod(split[i + 1 : day + 1])) for i in past])
        outcomes[k] = float(fsum(float(closes[day] - x) for x in common) > 0.0)
    return outcomes


def timing_signals(tape: Tape, recorded: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    tape.validate()
    ends = tape.month_ends()
    return ends, _signals(tape, ends, recorded)


def simulate(tape: Tape, start: int, end: int, allocations: Mapping[int, float], *,
             initial: float = INITIAL, rate: float = COST, validate: bool = True) -> OpenPath:
    if validate:
        tape.validate()
    if not 0 <= start < end < len(tape.date) or start not in allocations or any(not start <= k < end for k in allocations):
        raise Ungradable("Allocation window must include initial opening and exclude forced liquidation.")
    if not np.isfinite(initial) or initial <= 0 or not 0 <= rate < 1:
        raise Ungradable("Invalid initial wealth or execution cost.")
    n = end - start + 1
    pre, post, cash_path, held_path, receivable_path, traded, fees, exposure = (np.zeros(n) for _ in range(8))
    requested = np.full(n, np.nan)
    cash, shares = float(initial), 0.0
    pending: dict[str, float] = {}
    entitlements: dict[int, list[Dividend]] = {}
    payments: dict[int, list[str]] = {}
    for event in tape.dividends:
        ex = int(np.searchsorted(tape.date, np.datetime64(event.ex_date, "D")))
        paid = int(np.searchsorted(tape.opens_at, np.datetime64(event.paid_at, "ns")))
        entitlements.setdefault(ex, []).append(event)
        payments.setdefault(paid, []).append(event.id)
    for i in range(start, end + 1):
        pos = i - start
        price = float(tape.open[i])
        shares *= float(tape.split[i])
        for event in entitlements.get(i, ()):
            pending[event.id] = shares * event.amount_per_share
        for identity in payments.get(i, ()):
            cash += pending.pop(identity, 0.0)
        receivable = float(sum(pending.values()))
        current = shares * price
        investable = cash + current
        pre[pos] = investable + receivable
        weight = 0.0 if i == end else allocations.get(i)
        if weight is not None:
            requested[pos] = weight
            target, traded[pos], fees[pos] = value_rebalance(investable, current, float(weight), rate)
            shares = target / price
            cash = investable - target - fees[pos]
            if cash < -1e-10 * max(1., investable):
                raise Ungradable("Portfolio borrowed cash.")
            cash = max(cash, 0.0)
        cash_path[pos], held_path[pos], receivable_path[pos] = cash, shares, receivable
        post[pos] = cash + shares * price + receivable
        exposure[pos] = shares * price / post[pos]
        if not np.isfinite(post[pos]) or post[pos] <= 0 or not np.isclose(post[pos], pre[pos] - fees[pos], rtol=1e-11, atol=1e-8):
            raise Ungradable("Opening cash, inventory and receivables do not reconcile.")
    return OpenPath(np.asarray(tape.date[start : end + 1], dtype="datetime64[D]"), pre, post, cash_path,
                    held_path, receivable_path, traded, fees, exposure, requested, initial)


def causal_weights(tape: Tape, month_ends: np.ndarray, signals: np.ndarray, recorded: np.ndarray,
                   first: int, last: int) -> tuple[np.ndarray, np.ndarray]:
    if first < SIGNAL_MONTHS - 1 + WARMUP + 1 or last >= len(month_ends) or last <= first:
        raise Ungradable("Insufficient completed paired shadow months or missing locked terminal month.")
    warm = SIGNAL_MONTHS - 1
    opens = month_ends + 1
    dates = np.asarray(tape.date, dtype="datetime64[D]")
    if len(signals) != len(month_ends) or np.isnan(signals[warm : last]).any():
        raise Ungradable("Missing required shadow timing signals.")
    gross_timing = simulate(tape, int(opens[warm]), int(opens[last]),
        {int(opens[k]): float(signals[k]) for k in range(warm, last)}, rate=0.0, validate=False)
    gross_spy = simulate(tape, int(opens[warm]), int(opens[last]),
        {int(opens[k]): 1.0 for k in range(warm, last)}, rate=0.0, validate=False)
    if not np.array_equal(gross_timing.dates, gross_spy.dates) or not np.array_equal(gross_timing.dates, dates[opens[warm]:opens[last]+1]):
        raise Ungradable("Shadow return dates do not align.")
    indices = opens[warm:last+1] - opens[warm]
    pair = np.column_stack((gross_timing.pre_nav[indices], gross_spy.pre_nav[indices]))
    returns = pair[1:] / pair[:-1] - 1
    weights = np.empty(last - first)
    for k in range(first, last):
        # End at the opening after month-end k-1; the opening after k is unknown.
        stop = k - warm - 1
        intervals = returns[stop - WARMUP:stop]
        ends = opens[k-WARMUP-1:k]
        if len(intervals) != WARMUP or not np.isfinite(intervals).all() or (np.asarray(tape.open_available_at)[ends] > recorded[k]).any():
            raise Ungradable(f"Missing, misaligned or late paired returns at {tape.date[month_ends[k]]}.")
        spread = np.std(intervals, axis=0, ddof=1)
        if not np.isfinite(spread).all() or spread[1] <= 1e-14:
            raise Ungradable("Undefined SPY shadow volatility.")
        weights[k-first] = min(1.0, float(spread[0] / spread[1]))
    return weights, returns


def drawdown(marks: np.ndarray) -> float:
    marks = np.asarray(marks, dtype=float)
    if len(marks) == 0 or not np.isfinite(marks).all() or (marks <= 0).any():
        raise Ungradable("Invalid wealth marks.")
    return float(np.max(1 - marks / np.maximum.accumulate(marks)))


def _underwater(path: OpenPath) -> dict[str, Any]:
    peak = path.initial
    dates = np.repeat(path.dates, 2)
    peak_day = dates[0]
    longest = 0
    underwater = False
    for day, mark in zip(dates, path.marks):
        if mark >= peak:
            if underwater:
                longest = max(longest, int((day - peak_day).astype(int)))
            peak, peak_day, underwater = mark, day, False
        else:
            underwater = True
    if underwater:
        longest = max(longest, int((dates[-1] - peak_day).astype(int)))
    return {"calendar_days": longest, "terminal_episode_right_censored": underwater}


def performance(path: OpenPath) -> dict[str, Any]:
    duration = int((path.dates[-1] - path.dates[0]).astype(int))
    if duration <= 0 or len(path.daily) < 2:
        raise Ungradable("Insufficient scored open-to-open returns.")
    marks = path.marks
    loss = 1 - marks / np.maximum.accumulate(marks)
    returns = path.daily
    n_tail = int(np.ceil(.05 * len(returns)))
    target = path.requested[:-1]
    target = target[np.isfinite(target)]
    return {
        "drawdown": float(loss.max()),
        "drawdown_trough": str(path.dates[int(loss.argmax()) // 2]),
        "cagr": float((path.post_nav[-1] / path.initial) ** (365.2425 / duration) - 1),
        "annualized_daily_volatility": float(np.std(returns, ddof=1) * np.sqrt(252)),
        "worst_daily_return": float(returns.min()),
        "worst_daily_return_date": str(path.dates[int(returns.argmin()) + 1]),
        "worst_5_percent_mean": float(np.mean(np.sort(returns)[:n_tail])),
        "tail_observations": n_tail,
        "underwater": _underwater(path),
        "trades": int(np.count_nonzero(path.traded > 0)),
        "target_switches": int(np.count_nonzero(np.diff(target) != 0)),
        "traded_dollars": float(path.traded.sum()),
        "turnover_one_way_per_year": float(np.sum(path.traded / (path.pre_nav - path.receivables)) / (duration / 365.2425)),
        "costs_dollars": float(path.fees.sum()),
        "average_post_open_exposure": float(path.exposure[:-1].mean()),
        "terminal_receivable": float(path.receivables[-1]),
    }


def verdict(benefit: float | None, growth: float | None, benefit_lower: float | None,
            growth_lower: float | None, comparable: bool, reason: str | None = None) -> dict[str, Any]:
    if not comparable:
        return {"outcome": "Ungradable", "reason": reason or "Integrity or volatility comparability failed."}
    if benefit is None or growth is None or not np.isfinite([benefit, growth]).all():
        return {"outcome": "Ungradable", "reason": "Missing or invalid sample estimates."}
    if benefit < .05 or growth < -.015:
        return {"outcome": "Miss", "reason": "At least one sample hurdle was missed."}
    if benefit_lower is None or growth_lower is None or not np.isfinite([benefit_lower, growth_lower]).all():
        return {"outcome": "Ungradable", "reason": "Missing or invalid required uncertainty estimates."}
    if benefit_lower <= .05 or growth_lower <= -.015:
        return {"outcome": "Inconclusive", "reason": "At least one lower bound did not clear its hurdle strictly."}
    return {"outcome": "Supports the risk objective", "reason": "Both lower bounds clear the registered hurdles."}


def paired_bootstrap(timing: OpenPath, comparator: OpenPath, monthly_open_positions: np.ndarray, *,
                     block: int = 12, reps: int = REPS, seed: int = SEED) -> dict[str, Any]:
    edges = np.asarray(monthly_open_positions, dtype=int)
    if len(edges) != MONTHS + 1 or edges[0] != 0 or edges[-1] != len(timing.dates)-1 or (np.diff(edges) <= 0).any():
        raise Ungradable("Paired bootstrap requires exactly 120 complete monthly intervals.")
    if not np.array_equal(timing.dates, comparator.dates) or MONTHS % block or block not in (6, 12, 24) or reps <= 0:
        raise Ungradable("Invalid paired bootstrap dates, block size or resample count.")
    a, b = timing.internal_factors, comparator.internal_factors
    chunks = [np.column_stack((a[lo:hi].ravel(), b[lo:hi].ravel())) for lo, hi in zip(edges[:-1], edges[1:])]
    rng = np.random.Generator(np.random.PCG64(seed))
    starts = rng.integers(0, MONTHS, size=(reps, MONTHS // block))
    sampled = (starts[:, :, None] + np.arange(block)) % MONTHS
    entry = np.array([timing.entry_factor, comparator.entry_factor])
    terminal = np.array([timing.terminal_factor, comparator.terminal_factor])
    duration = int((timing.dates[-1] - timing.dates[0]).astype(int))
    benefit, growth = np.empty(reps), np.empty(reps)
    for row, selection in enumerate(sampled.reshape(reps, MONTHS)):
        factors = np.vstack((np.ones(2), entry, np.concatenate([chunks[i] for i in selection]), terminal))
        wealth = np.cumprod(factors, axis=0)
        dd = np.max(1 - wealth / np.maximum.accumulate(wealth, axis=0), axis=0)
        g = wealth[-1] ** (365.2425 / duration) - 1
        benefit[row], growth[row] = dd[1] - dd[0], g[0] - g[1]
    return {"months_per_block": block, "draws": reps, "seed": seed,
            "benefit_lower": float(np.quantile(benefit, .025, method="linear")),
            "growth_lower": float(np.quantile(growth, .025, method="linear")),
            "conditional_on_realized_allocations": True,
            "entry_and_terminal_factors_each_once": True}


def score_synthetic(tape: Tape, recorded: np.ndarray, first_month_end: np.datetime64, *,
                    bootstrap: bool = True, reps: int = REPS) -> dict[str, Any]:
    """Evaluate explicit synthetic histories; this kernel cannot load data or activate a study."""
    try:
        tape.validate()
        ends = tape.month_ends()
        hits = np.flatnonzero(np.asarray(tape.date)[ends] == np.datetime64(first_month_end, "D"))
        if len(hits) != 1:
            raise Ungradable("Locked first signal is not a complete month-end.")
        first = int(hits[0])
        last = first + MONTHS
        if last >= len(ends) or ends[last] + 1 != len(tape.date) - 1:
            raise Ungradable("The supplied session tape must end at the locked terminal open after 120 months.")
        signals = _signals(tape, ends, recorded, stop=last)
        weights, _ = causal_weights(tape, ends, signals, np.asarray(recorded), first, last)
        opens = ends[first:last+1] + 1
        target = {"timing": signals[first:last], "matched": weights, "spy": np.ones(MONTHS), "fixed70": np.full(MONTHS, .7)}
        paths = {name: simulate(tape, int(opens[0]), int(opens[-1]), dict(zip(opens[:-1].tolist(), w.tolist())),
                               validate=False) for name, w in target.items()}
        stats = {name: performance(p) for name, p in paths.items()}
        t, c = stats["timing"], stats["matched"]
        ratio = t["annualized_daily_volatility"] / c["annualized_daily_volatility"] if c["annualized_daily_volatility"] > 0 else None
        comparable = ratio is not None and np.isfinite(ratio) and .85 <= ratio <= 1.15
        b = c["drawdown"] - t["drawdown"]
        g = t["cagr"] - c["cagr"]
        uncertainty = {str(block): paired_bootstrap(paths["timing"], paths["matched"], opens - opens[0], block=block, reps=reps)
                       for block in (12, 6, 24)} if bootstrap else {}
        lower = uncertainty.get("12", {})
        enough = bootstrap and reps == REPS
        result = verdict(b, g, lower.get("benefit_lower"), lower.get("growth_lower"), comparable and enough,
                         "Volatility match inadequate." if not comparable else "Required locked bootstrap was not fully executed." if not enough else None)
        expensive = {name: performance(simulate(tape, int(opens[0]), int(opens[-1]), dict(zip(opens[:-1].tolist(), w.tolist())),
                        rate=.001, validate=False)) for name, w in target.items()}
        relative = {name: {"drawdown_benefit": stats[name]["drawdown"] - t["drawdown"],
                           "growth_difference": t["cagr"] - stats[name]["cagr"]}
                    for name in ("spy", "fixed70")}
        return {"verdict": result, "drawdown_benefit": b, "growth_difference": g,
                "volatility_ratio": ratio, "volatility_comparable": bool(comparable),
                "exposure_difference": t["average_post_open_exposure"] - c["average_post_open_exposure"],
                "performance": stats, "matched_weights": weights.tolist(), "opening_positions": opens.tolist(),
                "relative_to_secondary_controls": relative, "missed_orders": [],
                "uncertainty": uncertainty, "cost_sensitivity_10bps": expensive,
                "treasury_cash_sensitivity": {"status": "missing", "reason": "No prevalidated vintage and availability inputs supplied."},
                "entry_and_terminal_factors": {name: (path.entry_factor, path.terminal_factor) for name, path in paths.items()}}
    except Ungradable as exc:
        return {"verdict": verdict(None, None, None, None, False, str(exc))}
