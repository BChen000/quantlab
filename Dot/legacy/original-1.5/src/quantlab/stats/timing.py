from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from ..data.market import MarketData
from ..engine.types import Execution
from ..engine.vector import execution_step, half_steps

FLOOR = 0.05


@dataclass(frozen=True)
class MonthlySchedule:
    before: np.ndarray
    after: np.ndarray
    cash_before: np.ndarray
    cash_after: np.ndarray
    signal_ratio: np.ndarray
    lookback: int
    first_scored: int
    rate: float
    trades_at_close: bool

    @property
    def months(self) -> int:
        return len(self.before) - self.first_scored

    def positions(self, growth: np.ndarray) -> np.ndarray:
        index = np.cumprod(np.insert(growth * self.signal_ratio, 0, 1.0, axis=-1), axis=-1)
        total = np.cumsum(np.insert(index, 0, 0.0, axis=-1), axis=-1)
        average = (total[..., self.lookback :] - total[..., : -self.lookback]) / self.lookback
        held = (index[..., self.lookback - 1 :] > average).astype(float)
        return held[..., self.first_scored - self.lookback + 1 :]

    def returns(self, position: np.ndarray, before: np.ndarray, after: np.ndarray) -> np.ndarray:
        scored = slice(self.first_scored, None)
        before, after = before[..., scored], after[..., scored]
        cash_before, cash_after = self.cash_before[scored], self.cash_after[scored]
        current = position[..., :-1]
        previous = np.concatenate((np.zeros_like(current[..., :1]), current[..., :-1]), axis=-1)
        growth = (previous * before + (1 - previous) * cash_before) * (
            current * after + (1 - current) * cash_after
        )
        if self.trades_at_close:
            fee = self._fee(current, position[..., 1:])
            fee[..., 0] *= self._fee(np.zeros_like(current[..., 0]), current[..., 0])
        else:
            fee = self._fee(previous, current)
        return growth * fee - cash_before * cash_after

    def _fee(self, old: np.ndarray, new: np.ndarray) -> np.ndarray:
        return np.where(new > old, 1 / (1 + self.rate), np.where(new < old, 1 - self.rate, 1.0))


def monthly_schedule(
    data: MarketData, params: dict[str, Any], execution: Execution, start: int
) -> MonthlySchedule:
    if data.close.shape[1] != 1 or params.get("offset_days", 0) != 0:
        raise ValueError("The monthly schedule needs one risky asset decided at the month end.")
    asset, cash = half_steps(data)
    asset_index = np.cumprod(asset[:, 0])
    cash_index = np.cumprod(cash)
    rows = np.flatnonzero(data.is_month_end)
    closes = 2 * rows + 1
    trades = np.array([execution_step(r, execution.fill) for r in rows[:-1]])
    basis = params.get("signal_price", "total_return")
    signal = (data.total_return_index() if basis == "total_return" else data.price_index())[rows, 0]
    before = asset_index[trades] / asset_index[closes[:-1]]
    after = asset_index[closes[1:]] / asset_index[trades]
    return MonthlySchedule(
        before=before,
        after=after,
        cash_before=cash_index[trades] / cash_index[closes[:-1]],
        cash_after=cash_index[closes[1:]] / cash_index[trades],
        signal_ratio=signal[1:] / signal[:-1] / (before * after),
        lookback=int(params["lookback_months"]),
        first_scored=int(np.searchsorted(rows, start)),
        rate=execution.cost_rate,
        trades_at_close=execution.fill == "same_close",
    )


def _ratio(sample: np.ndarray, periods: float) -> np.ndarray:
    return sample.mean(axis=-1) / sample.std(axis=-1) * np.sqrt(periods)


def _gap(
    plan: MonthlySchedule, position: np.ndarray, before: np.ndarray, after: np.ndarray, periods: float
) -> np.ndarray:
    held = np.ones_like(position)
    return _ratio(plan.returns(position, before, after), periods) - _ratio(
        plan.returns(held, before, after), periods
    )


def circular_shift_test(plan: MonthlySchedule, periods: float) -> dict[str, Any]:
    position = plan.positions(plan.before * plan.after)
    held, unheld = position[:-1], position[-1]
    size = len(held)
    index = (np.arange(size)[None, :] - np.arange(size)[:, None]) % size
    shifted = np.column_stack((held[index], np.full(size, unheld)))
    values = _ratio(plan.returns(shifted, plan.before, plan.after), periods)
    return {
        "observed_sharpe": float(values[0]),
        "average_sharpe_of_shifted_signals": float(values[1:].mean()),
        "shifts": int(size - 1),
        "tail": "greater",
        "p_value": float((values >= values[0] - 1e-12).sum() / size),
    }


def no_trend_simulation(
    plan: MonthlySchedule, periods: float, reps: int, seed: int, method: str, alpha: float = 0.05
) -> dict[str, Any]:
    if method not in ("shuffle", "random_sign"):
        raise ValueError("method must be shuffle or random_sign")
    rng = np.random.default_rng(seed)
    first = plan.before - plan.cash_before
    second = plan.after - plan.cash_after
    size = len(first)
    actual = plan.positions(plan.before * plan.after)
    observed = float(_gap(plan, actual, plan.before, plan.after, periods))
    parts = []
    done = 0
    while done < reps:
        count = min(500, reps - done)
        if method == "shuffle":
            order = rng.permuted(np.tile(np.arange(size), (count, 1)), axis=1)
            fake_first, fake_second = first[order], second[order]
        else:
            sign = rng.choice((-1.0, 1.0), size=(count, size))
            fake_first = first.mean() + (first - first.mean()) * sign
            fake_second = second.mean() + (second - second.mean()) * sign
        before = np.maximum(plan.cash_before + fake_first, FLOOR)
        after = np.maximum(plan.cash_after + fake_second, FLOOR)
        parts.append(_gap(plan, plan.positions(before * after), before, after, periods))
        done += count
    draws = np.concatenate(parts)
    return {
        "method": method,
        "observed_sharpe_difference": observed,
        "average_without_trends": float(draws.mean()),
        "low": float(np.quantile(draws, alpha / 2)),
        "high": float(np.quantile(draws, 1 - alpha / 2)),
        "level": 1 - alpha,
        "reps": int(reps),
        "tail": "greater",
        "p_value": float(((draws >= observed).sum() + 1) / (reps + 1)),
    }
