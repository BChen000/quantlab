from __future__ import annotations

from typing import Any, Iterable

import numpy as np

from ..engine.types import BacktestResult
from .metrics import sharpe

COUNTS = (1, 5, 10)


def equity_without(result: BacktestResult, dropped: Iterable[int]) -> np.ndarray:
    idle = result.cash_growth if result.idle_growth is None else result.idle_growth
    ratio = np.ones(len(result.equity))
    for number in dropped:
        trip = result.trips[number]
        entry, leave = trip["entry"], trip["exit"]
        if leave > entry:
            waiting = trip["before"] * np.cumprod(np.concatenate(([1.0], idle[entry + 1 : leave])))
            ratio[entry:leave] *= waiting / result.equity[entry:leave]
        ratio[leave:] *= trip["before"] * trip["idle"] / trip["after"]
    return result.equity * ratio


def _figures(equity: np.ndarray, result: BacktestResult, periods: float) -> dict[str, float]:
    years = (result.dates[-1] - result.dates[0]).astype("timedelta64[D]").astype(int) / 365.25
    excess = equity[1:] / equity[:-1] - result.cash_growth[1:]
    return {
        "cagr": float((equity[-1] / equity[0]) ** (1 / years) - 1),
        "sharpe": sharpe(excess, periods),
        "final_value_of_1": float(equity[-1] / equity[0]),
    }


def trade_dependence(result: BacktestResult, periods: float) -> dict[str, Any] | None:
    if not result.trips:
        return None
    growth = np.array([t["after"] / t["before"] for t in result.trips])
    gain = np.log(growth) - np.log([t["idle"] for t in result.trips])
    order = np.argsort(-gain, kind="stable")
    total = float(gain.sum())
    wins, losses = growth[growth > 1] - 1, 1 - growth[growth <= 1]
    rows = []
    for side, ranked in (("best", order), ("worst", order[::-1])):
        for count in COUNTS:
            if count >= len(order):
                continue
            chosen = ranked[:count]
            rows.append(
                {
                    "removed": side,
                    "count": count,
                    **_figures(equity_without(result, chosen.tolist()), result, periods),
                    "log_growth_removed": float(gain[chosen].sum()),
                }
            )
    return {
        "trades": len(growth),
        "winners": float((growth > 1).mean()),
        "average_return": float(growth.mean() - 1),
        "median_return": float(np.median(growth) - 1),
        "profit_factor": float(wins.sum() / losses.sum()) if losses.sum() > 0 else None,
        "log_growth_above_cash": total,
        "all_trades": _figures(result.equity, result, periods),
        "rows": rows,
        "best_trades": [
            {
                "entry": str(result.dates[result.trips[k]["entry"]]),
                "exit": str(result.dates[result.trips[k]["exit"]]),
                "return": float(growth[k] - 1),
            }
            for k in order[: max(COUNTS)]
        ],
    }
