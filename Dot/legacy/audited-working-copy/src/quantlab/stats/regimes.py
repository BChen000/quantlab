from __future__ import annotations

from bisect import bisect_left, insort
from typing import Any

import numpy as np

from ..data.market import MarketData
from ..engine.types import BacktestResult
from .metrics import sharpe

WINDOWS = {"NYSE": (200, 21), "24x7": (200, 30), "monthly": (10, 12)}
DEEP = 0.2


def regime_labels(data: MarketData) -> dict[str, np.ndarray]:
    slow, fast = WINDOWS[data.calendar]
    index = np.cumprod(data.close_growth().mean(axis=1))
    rows = len(index)
    trend = np.full(rows, "", dtype=object)
    windows = np.lib.stride_tricks.sliding_window_view(index, slow)
    above = index[slow - 1 :] > windows.mean(axis=1)
    trend[slow - 1 :] = np.where(above, "above its long average", "below its long average")
    moves = np.concatenate(([np.nan], np.diff(np.log(index))))
    spread = np.full(rows, np.nan)
    spread[fast:] = np.lib.stride_tricks.sliding_window_view(moves[1:], fast).std(axis=1, ddof=1)
    calm = np.full(rows, "", dtype=object)
    seen: list[float] = []
    for row in range(rows):
        if np.isnan(spread[row]):
            continue
        insort(seen, float(spread[row]))
        if len(seen) >= slow:
            place = bisect_left(seen, float(spread[row]))
            calm[row] = "more volatile than usual" if 2 * place >= len(seen) else "calmer than usual"
    fall = index / np.maximum.accumulate(index) - 1
    depth = np.where(fall <= -DEEP, "20% or more below its peak", "within 20% of its peak").astype(object)
    known = {"trend": trend, "volatility": calm, "distance from peak": depth}
    return {name: np.concatenate(([""], values[:-1])).astype(object) for name, values in known.items()}


def regime_table(
    data: MarketData, strategy: BacktestResult, hold: BacktestResult, start: int
) -> list[dict[str, Any]]:
    periods = data.periods_per_year
    years = (strategy.dates[-1] - strategy.dates[0]).astype("timedelta64[D]").astype(int) / 365.25
    mine, base = np.log1p(strategy.returns), np.log1p(hold.returns)
    weights = strategy.exposure[1:].sum(axis=1)
    out = []
    for name, labels in regime_labels(data).items():
        inside = labels[start + 1 :]
        for label in sorted(set(inside)):
            pick = inside == label
            out.append(
                {
                    "kind": name,
                    "regime": label or "not enough history",
                    "share_of_time": float(pick.mean()),
                    "strategy_log_growth_per_year": float(mine[pick].sum() / years),
                    "buy_and_hold_log_growth_per_year": float(base[pick].sum() / years),
                    "difference": float((mine[pick] - base[pick]).sum() / years),
                    "strategy_sharpe": sharpe(strategy.excess_returns[pick], periods) if pick.sum() > 2 else None,
                    "buy_and_hold_sharpe": sharpe(hold.excess_returns[pick], periods) if pick.sum() > 2 else None,
                    "average_exposure": float(weights[pick].mean()),
                }
            )
    return out
