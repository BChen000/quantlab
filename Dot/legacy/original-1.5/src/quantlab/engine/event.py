from __future__ import annotations

from typing import Any

import numpy as np

from ..data.market import MarketData
from ..strategies.registry import Decide
from .types import BacktestResult, Execution, check_targets


class Account:
    def __init__(self, assets: int, execution: Execution) -> None:
        self.shares = np.zeros(assets)
        self.cash = execution.initial_capital
        self.execution = execution
        self.traded = 0.0
        self.cost = 0.0

    def value(self, prices: np.ndarray) -> float:
        return self.cash + sum(s * p for s, p in zip(self.shares, prices) if s)

    def overnight(self, cash_growth: float, split: np.ndarray, dividend: np.ndarray) -> np.ndarray:
        self.cash *= cash_growth
        self.shares = self.shares * split
        return self.shares * dividend

    def receive(self, dividends: np.ndarray, prices: np.ndarray) -> None:
        for asset, amount in enumerate(dividends):
            if amount == 0:
                continue
            if self.execution.reinvest_dividends:
                self.shares[asset] += amount / prices[asset]
            else:
                self.cash += amount

    def _fee(self, quantity: float, price: float) -> float:
        rules = self.execution
        return abs(quantity) * (price * rules.cost_rate + rules.commission_per_share)

    def _wanted(self, target: np.ndarray, prices: np.ndarray, equity: float) -> np.ndarray:
        with np.errstate(invalid="ignore", divide="ignore"):
            wanted = np.where(target > 0, target * equity / prices, 0.0)
        return np.floor(wanted + 1e-9) if self.execution.whole_shares else wanted

    def _affordable_equity(self, target: np.ndarray, prices: np.ndarray, before: float) -> float:
        low, high = 0.0, before
        for _ in range(200):
            middle = 0.5 * (low + high)
            change = self._wanted_exact(target, prices, middle) - self.shares
            fees = sum(self._fee(q, p) for q, p in zip(change, prices) if q)
            if before - fees > middle:
                low = middle
            else:
                high = middle
            if high - low <= 1e-16 * before:
                break
        return 0.5 * (low + high)

    def _wanted_exact(self, target: np.ndarray, prices: np.ndarray, equity: float) -> np.ndarray:
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(target > 0, target * equity / prices, 0.0)

    def rebalance(
        self, target: np.ndarray, prices: np.ndarray, known_volume: np.ndarray | None
    ) -> bool:
        before = self.value(prices)
        equity = self._affordable_equity(target, prices, before)
        change = self._wanted(target, prices, equity) - self.shares
        limit = self.execution.max_participation
        complete = True
        if limit is not None:
            if known_volume is None:
                raise ValueError("A volume limit needs volume data.")
            cap = limit * np.nan_to_num(known_volume)
            if self.execution.whole_shares:
                cap = np.floor(cap)
            complete = bool((np.abs(change) <= cap).all())
            change = np.clip(change, -cap, cap)
        for asset in np.argsort(change):
            quantity = change[asset]
            if quantity == 0:
                continue
            price = prices[asset]
            fee = self._fee(quantity, price)
            self.shares[asset] += quantity
            self.cash -= quantity * price + fee
            self.traded += abs(quantity) * price / before
            self.cost += fee / before
        return complete


def run_event(
    data: MarketData,
    decide: Decide,
    params: dict[str, Any],
    execution: Execution,
    start: int,
    latest: Decide | None = None,
) -> BacktestResult:
    if (execution.fill == "next_open" or execution.hold == "overnight") and data.open is None:
        raise ValueError("Trading at the open needs opening prices.")
    rows, cols = data.close.shape
    account = Account(cols, execution)
    equity = np.empty(rows - start)
    weights = np.zeros((rows - start, cols))
    traded = np.zeros(rows - start)
    costs = np.zeros(rows - start)
    pending: np.ndarray | None = None
    for day in range(start, rows):
        slot = day - start
        account.traded = 0.0
        account.cost = 0.0
        close = data.close[day]
        if day > start:
            first_price = close if data.open is None else data.open[day]
            volume = None if data.volume is None else data.volume[day - 1]
            due = account.overnight(data.idle[day], data.split[day], data.dividend[day])
            account.receive(due, first_price)
            if execution.hold == "overnight" and account.shares.any():
                account.rebalance(np.zeros(cols), first_price, volume)
            if pending is not None and execution.fill == "next_open":
                if account.rebalance(pending, first_price, volume):
                    pending = None
            elif pending is not None and execution.fill == "next_close":
                if account.rebalance(pending, close, volume):
                    pending = None
        visible = data.head(day + 1)
        decision = decide(visible, params) if latest is None else latest(visible, params)[None, :]
        check_targets(decision[-1:], visible.close[-1:], execution.max_gross)
        if not np.isnan(decision[-1]).any():
            pending = decision[-1].copy()
            if execution.fill == "same_close":
                volume = None if data.volume is None else data.volume[day - 1]
                if account.rebalance(pending, close, volume):
                    pending = None
        value = account.value(close)
        held = np.where(account.shares != 0, account.shares * np.nan_to_num(close), 0.0)
        equity[slot] = value if slot else execution.initial_capital
        weights[slot] = held / value
        traded[slot] = account.traded
        costs[slot] = account.cost
    return BacktestResult(
        dates=data.dates[start:],
        equity=equity,
        cash_growth=np.concatenate(([1.0], data.cash_growth[start + 1 :])),
        weights=weights,
        traded=traded,
        costs=costs,
    )
