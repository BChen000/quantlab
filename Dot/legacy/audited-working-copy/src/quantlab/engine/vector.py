from __future__ import annotations

import numpy as np

from ..data.market import MarketData
from .types import BacktestResult, Execution, check_targets


def half_steps(data: MarketData) -> tuple[np.ndarray, np.ndarray]:
    rows, cols = data.close.shape
    overnight = np.ones((rows, cols))
    session = np.ones((rows, cols))
    if data.open is None:
        overnight[1:] = data.split[1:] * (data.close[1:] + data.dividend[1:]) / data.close[:-1]
    else:
        overnight[1:] = data.split[1:] * (data.open[1:] + data.dividend[1:]) / data.close[:-1]
        session[1:] = data.close[1:] / data.open[1:]
    asset = np.empty((2 * rows, cols))
    asset[0::2] = overnight
    asset[1::2] = session
    cash = np.ones(2 * rows)
    cash[0::2] = data.idle
    return np.where(np.isfinite(asset), asset, 1.0), cash


def execution_step(row: int, fill: str) -> int:
    return {"next_open": 2 * row + 2, "next_close": 2 * row + 3, "same_close": 2 * row + 1}[fill]


def trades(
    targets: np.ndarray, active: np.ndarray, execution: Execution, start: int, final: int
) -> list[tuple[int, np.ndarray]]:
    out = []
    for row in np.flatnonzero(active):
        step = execution_step(row, execution.fill)
        if row < start or step > final:
            continue
        out.append((step, targets[row]))
        if execution.hold == "overnight" and step < final and targets[row].any():
            out.append((step + 1, np.zeros(targets.shape[1])))
    return out


def _equity_after_costs(before: float, held: np.ndarray, target: np.ndarray, rate: float) -> float:
    after = before
    for _ in range(100):
        updated = before - rate * np.abs(target * after - held).sum()
        if abs(updated - after) <= 1e-15 * before:
            return updated
        after = updated
    return after


def run_vector(
    data: MarketData, targets: np.ndarray, execution: Execution, start: int
) -> BacktestResult:
    if (execution.fill == "next_open" or execution.hold == "overnight") and data.open is None:
        raise ValueError("Trading at the open needs opening prices.")
    if execution.commission_per_share or execution.whole_shares or execution.max_participation:
        raise ValueError("Per-share costs, whole shares and volume limits need the event engine.")
    if not execution.reinvest_dividends:
        raise ValueError("The vector engine always reinvests dividends.")
    active = check_targets(targets, data.close, execution.max_gross)
    asset, cash = half_steps(data)
    rows, cols = data.close.shape
    final = 2 * rows - 1
    origin = 2 * start + 1
    asset[: origin + 1] = 1.0
    cash[: origin + 1] = 1.0
    asset_index = np.cumprod(asset, axis=0)
    cash_index = np.cumprod(cash)
    decisions = trades(targets, active, execution, start, final)
    equity = np.full(2 * rows, np.nan)
    weights = np.zeros((2 * rows, cols))
    traded = np.zeros(rows)
    costs = np.zeros(rows)
    held = np.zeros(cols)
    cash_held = execution.initial_capital
    at = origin
    trips: list[dict[str, float]] = []
    entered: tuple[int, float] | None = None
    equity[origin] = cash_held
    for number in range(len(decisions) + 1):
        stop = decisions[number][0] if number < len(decisions) else final
        span = slice(at, stop + 1)
        sleeves = held * asset_index[span] / asset_index[at]
        cash_path = cash_held * cash_index[span] / cash_index[at]
        total = sleeves.sum(axis=1) + cash_path
        equity[span] = total
        weights[span] = sleeves / total[:, None]
        held = sleeves[-1]
        cash_held = cash_path[-1]
        at = stop
        if number == len(decisions):
            break
        target = decisions[number][1]
        before = float(total[-1])
        after = _equity_after_costs(before, held, target, execution.cost_rate)
        day = stop // 2
        traded[day] += np.abs(target * after - held).sum() / before
        costs[day] += (before - after) / before
        if entered is None and target.any():
            entered = (stop, before)
        elif entered is not None and not target.any():
            trips.append(_trip(entered, stop, after, cash_index, start))
            entered = None
        held = target * after
        cash_held = after - held.sum()
        equity[stop] = after
        weights[stop] = target
    if entered is not None:
        trips.append(_trip(entered, final, float(equity[final]), cash_index, start))
    equity[origin] = execution.initial_capital
    closes = slice(origin, None, 2)
    return BacktestResult(
        dates=data.dates[start:],
        equity=equity[closes],
        cash_growth=np.concatenate(([1.0], data.cash_growth[start + 1 :])),
        weights=weights[closes],
        traded=traded[start:],
        costs=costs[start:],
        trips=tuple(trips),
        idle_growth=np.concatenate(([1.0], data.idle[start + 1 :])),
    )


def _trip(entered: tuple[int, float], stop: int, after: float, cash_index: np.ndarray, start: int) -> dict[str, float]:
    step, before = entered
    return {
        "entry": step // 2 - start,
        "exit": stop // 2 - start,
        "before": before,
        "after": after,
        "idle": float(cash_index[stop] / cash_index[step]),
    }
