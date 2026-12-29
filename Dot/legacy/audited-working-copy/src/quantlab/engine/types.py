from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

FILLS = ("next_open", "next_close", "same_close")
HOLDS = ("until_changed", "overnight")


@dataclass(frozen=True)
class Execution:
    fill: str = "next_open"
    half_spread_bps: float = 2.0
    slippage_bps: float = 3.0
    commission_per_share: float = 0.0
    initial_capital: float = 100_000.0
    whole_shares: bool = False
    reinvest_dividends: bool = True
    max_participation: float | None = None
    max_gross: float = 1.0
    hold: str = "until_changed"

    def __post_init__(self) -> None:
        if self.fill not in FILLS:
            raise ValueError(f"fill must be one of {FILLS}")
        if self.hold not in HOLDS:
            raise ValueError(f"hold must be one of {HOLDS}")
        if self.hold == "overnight" and (self.fill != "same_close" or self.max_participation):
            raise ValueError("Holding overnight needs a same_close fill and no volume limit.")
        if min(self.half_spread_bps, self.slippage_bps, self.commission_per_share) < 0:
            raise ValueError("Costs cannot be negative.")
        if self.initial_capital <= 0 or self.max_gross <= 0:
            raise ValueError("Capital and gross limit must be positive.")
        if self.max_participation is not None and not 0 < self.max_participation <= 1:
            raise ValueError("max_participation must be in (0, 1].")

    @property
    def cost_rate(self) -> float:
        return (self.half_spread_bps + self.slippage_bps) / 1e4

    @classmethod
    def from_spec(cls, spec: dict[str, Any]) -> "Execution":
        return cls(**spec)


@dataclass(frozen=True)
class BacktestResult:
    dates: np.ndarray
    equity: np.ndarray
    cash_growth: np.ndarray
    weights: np.ndarray
    traded: np.ndarray
    costs: np.ndarray
    trips: tuple[dict[str, Any], ...] | None = None
    idle_growth: np.ndarray | None = None
    exposure_weights: np.ndarray | None = None

    @property
    def exposure(self) -> np.ndarray:
        return self.weights if self.exposure_weights is None else self.exposure_weights

    @property
    def returns(self) -> np.ndarray:
        return self.equity[1:] / self.equity[:-1] - 1

    @property
    def excess_returns(self) -> np.ndarray:
        return self.returns - (self.cash_growth[1:] - 1)

    def monthly(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        months = self.dates.astype("datetime64[M]")
        last = np.flatnonzero(np.concatenate((months[1:] != months[:-1], [True])))
        cash_index = np.cumprod(np.concatenate(([1.0], self.cash_growth[1:])))
        total = self.equity[last][1:] / self.equity[last][:-1] - 1
        cash = cash_index[last][1:] / cash_index[last][:-1] - 1
        return months[last][1:], total, cash


def check_targets(targets: np.ndarray, close: np.ndarray, max_gross: float) -> np.ndarray:
    if targets.shape != close.shape:
        raise ValueError("Targets and prices have different shapes.")
    active = ~np.isnan(targets).any(axis=1)
    partial = np.isnan(targets).any(axis=1) & ~np.isnan(targets).all(axis=1)
    if partial.any():
        raise ValueError("A decision must give a weight for every asset.")
    chosen = targets[active]
    if (chosen < 0).any():
        raise ValueError("Short positions are not supported.")
    if (chosen.sum(axis=1) > max_gross + 1e-9).any():
        raise ValueError("Weights exceed the gross exposure limit.")
    if (np.isnan(close[active]) & (chosen > 0)).any():
        raise ValueError("A decision buys an asset that has no price yet.")
    return active
