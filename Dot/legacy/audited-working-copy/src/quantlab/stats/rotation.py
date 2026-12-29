from __future__ import annotations

from typing import Any

import numpy as np

from ..data.market import MarketData
from ..engine.types import Execution, check_targets
from ..engine.vector import half_steps, trades


def _fee(old: np.ndarray, new: np.ndarray, rate: float) -> np.ndarray:
    return np.where(new > old, 1 / (1 + rate), np.where(new < old, 1 - rate, 1.0))


def rotation_test(
    data: MarketData, targets: np.ndarray, execution: Execution, start: int, periods: float
) -> dict[str, Any] | None:
    if data.close.shape[1] != 1:
        return None
    active = check_targets(targets, data.close, execution.max_gross)
    if not np.isin(targets[active], (0.0, 1.0)).all():
        return None
    final = 2 * data.rows - 1
    origin = 2 * start + 1
    held = np.zeros(final - origin)
    ending: float | None = None
    for step, target in trades(targets, active, execution, start, final):
        if step == final:
            ending = float(target[0])
        else:
            held[step - origin :] = target[0]
    asset, cash = half_steps(data)
    asset, cash = asset[origin + 1 :, 0], cash[origin + 1 :]
    bills = cash.reshape(-1, 2).prod(axis=1)
    days = held.reshape(-1, 2)
    size = len(days)
    ratios = np.empty(size)
    for first in range(0, size, 200):
        moves = np.arange(first, min(first + 200, size))
        index = (np.arange(size)[None, :] - moves[:, None]) % size
        weight = days[index].reshape(len(moves), -1)
        growth = np.where(weight > 0, asset, cash)
        after = np.empty_like(weight)
        after[:, :-1] = weight[:, 1:]
        after[:, -1] = weight[:, -1] if ending is None else ending
        growth = growth * _fee(weight, after, execution.cost_rate)
        growth[:, 0] *= _fee(np.zeros(len(moves)), weight[:, 0], execution.cost_rate)
        excess = growth.reshape(len(moves), size, 2).prod(axis=2) - bills
        ratios[moves] = excess.mean(axis=1) / excess.std(axis=1, ddof=1) * np.sqrt(periods)
    return {
        "basis": "monthly returns" if data.calendar == "monthly" else "daily returns",
        "observed_sharpe": float(ratios[0]),
        "average_sharpe_of_shifted_signals": float(ratios[1:].mean()),
        "shifts": int(size - 1),
        "tail": "greater",
        "p_value": float((ratios >= ratios[0] - 1e-12).sum() / size),
    }
