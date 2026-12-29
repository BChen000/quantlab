from __future__ import annotations

from typing import Any

import numpy as np

from ..data.market import MarketData
from ..engine.types import BacktestResult, Execution
from ..engine.vector import run_vector
from ..strategies.registry import Decide
from .metrics import sharpe


def walk_forward(
    data: MarketData,
    decide: Decide,
    grid: list[dict[str, Any]],
    execution: Execution,
    start: int,
    train_months: int,
    step_months: int,
    expanding: bool = True,
) -> tuple[BacktestResult, list[dict[str, Any]], int]:
    decisions = [decide(data, params) for params in grid]
    runs = [run_vector(data, targets, execution, start) for targets in decisions]
    schedule = np.flatnonzero(data.is_month_end)
    schedule = schedule[schedule >= start]
    if len(schedule) <= train_months:
        raise ValueError("Not enough history for this walk-forward.")
    stitched = np.full(data.close.shape, np.nan)
    choices = []
    for number in range(train_months, len(schedule), step_months):
        now = schedule[number]
        since = start if expanding else schedule[number - train_months]
        scores = [
            sharpe(run.excess_returns[since - start : now - start], data.periods_per_year)
            for run in runs
        ]
        best = int(np.argmax(scores))
        until = schedule[number + step_months] if number + step_months < len(schedule) else data.rows
        stitched[now:until] = decisions[best][now:until]
        choices.append(
            {
                "date": str(data.dates[now]),
                "chosen": grid[best],
                "training_sharpe": float(scores[best]),
            }
        )
    first = int(schedule[train_months])
    return run_vector(data, stitched, execution, first), choices, first
