from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np

from .calendar import sessions_after_month_end

CALENDARS = ("NYSE", "24x7", "monthly")


@dataclass(frozen=True)
class MarketData:
    dates: np.ndarray
    symbols: tuple[str, ...]
    close: np.ndarray
    dividend: np.ndarray
    split: np.ndarray
    cash_growth: np.ndarray
    calendar: str
    open: np.ndarray | None = None
    volume: np.ndarray | None = None
    high: np.ndarray | None = None
    low: np.ndarray | None = None
    after_month_end: np.ndarray = field(default=None)
    idle_growth: np.ndarray | None = None

    def __post_init__(self) -> None:
        rows, cols = self.close.shape
        if self.calendar not in CALENDARS:
            raise ValueError(f"Unknown calendar {self.calendar}")
        if len(self.dates) != rows or len(self.symbols) != cols:
            raise ValueError("Dates, symbols and prices do not line up.")
        if rows > 1 and not (np.diff(self.dates).astype(int) > 0).all():
            raise ValueError("Dates must be strictly increasing.")
        for name in ("dividend", "split", "open", "volume", "high", "low"):
            block = getattr(self, name)
            if block is not None and block.shape != self.close.shape:
                raise ValueError(f"{name} has the wrong shape.")
        if self.idle_growth is not None and (
            self.idle_growth.shape != (rows,) or not (self.idle_growth > 0).all()
        ):
            raise ValueError("Idle cash growth must be one positive number per date.")
        if self.cash_growth.shape != (rows,) or not (self.cash_growth > 0).all():
            raise ValueError("Cash growth must be one positive number per date.")
        with np.errstate(invalid="ignore"):
            if (self.close <= 0).any() or (self.split <= 0).any() or (self.dividend < 0).any():
                raise ValueError("Prices and splits must be positive, dividends non-negative.")
        if self.after_month_end is None:
            object.__setattr__(
                self, "after_month_end", sessions_after_month_end(self.dates, self.calendar)
            )

    @property
    def rows(self) -> int:
        return len(self.dates)

    @property
    def idle(self) -> np.ndarray:
        return self.cash_growth if self.idle_growth is None else self.idle_growth

    @property
    def periods_per_year(self) -> float:
        return {"NYSE": 252.0, "24x7": 365.0, "monthly": 12.0}[self.calendar]

    @property
    def is_month_end(self) -> np.ndarray:
        return self.after_month_end == 0

    def head(self, rows: int) -> "MarketData":
        cut = slice(0, rows)
        return replace(
            self,
            dates=self.dates[cut],
            close=self.close[cut],
            dividend=self.dividend[cut],
            split=self.split[cut],
            cash_growth=self.cash_growth[cut],
            open=None if self.open is None else self.open[cut],
            volume=None if self.volume is None else self.volume[cut],
            high=None if self.high is None else self.high[cut],
            low=None if self.low is None else self.low[cut],
            after_month_end=self.after_month_end[cut],
            idle_growth=None if self.idle_growth is None else self.idle_growth[cut],
        )

    def adjusted(self, name: str) -> np.ndarray:
        return getattr(self, name) * np.cumprod(self.split, axis=0)

    def close_growth(self) -> np.ndarray:
        growth = np.ones_like(self.close)
        growth[1:] = self.split[1:] * (self.close[1:] + self.dividend[1:]) / self.close[:-1]
        return growth

    def total_return_index(self) -> np.ndarray:
        growth = self.close_growth()
        started = np.maximum.accumulate(np.isfinite(self.close), axis=0)
        index = np.cumprod(np.where(np.isfinite(growth), growth, 1.0), axis=0)
        return np.where(started, index, np.nan)

    def price_index(self) -> np.ndarray:
        growth = np.ones_like(self.close)
        growth[1:] = self.split[1:] * self.close[1:] / self.close[:-1]
        started = np.maximum.accumulate(np.isfinite(self.close), axis=0)
        index = np.cumprod(np.where(np.isfinite(growth), growth, 1.0), axis=0)
        return np.where(started, index, np.nan)

    def cash_index(self) -> np.ndarray:
        return np.cumprod(np.concatenate(([1.0], self.cash_growth[1:])))
