from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

SATOSHI = 100_000_000

def carried_mark_summary(volume: np.ndarray) -> dict[str, int | str | None]:
    count = len(volume)
    live = np.flatnonzero(volume > 0)
    empty = int(count - len(live))
    # Leading empty bars have no observable preceding trade in this snapshot.
    unknown = int(live[0]) if len(live) else count
    maximum = int(np.diff(np.append(live, count)).max() - 1) if len(live) else None
    return {
        "carried_minutes": empty,
        "max_known_age_minutes": maximum,
        "leading_age_unknown_minutes": unknown,
        "age_basis": "minutes after the latest positive-volume source bar",
    }



@dataclass(frozen=True)
class MinuteData:
    first: int
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray

    @classmethod
    def from_frame(cls, frame: pd.DataFrame) -> "MinuteData":
        minute = frame["minute"].to_numpy()
        if len(minute) == 0 or int(minute[-1]) - int(minute[0]) != len(minute) - 1:
            raise ValueError("The minutes have gaps.")
        return cls(int(minute[0]), *(frame[n].to_numpy(dtype=float) for n in ("open", "high", "low", "close", "volume")))

    @property
    def size(self) -> int:
        return len(self.close)

    @property
    def average(self) -> np.ndarray:
        return (self.open + self.high + self.low + self.close) / 4

    def average_at(self, bar: int) -> float:
        return float((self.open[bar] + self.high[bar] + self.low[bar] + self.close[bar]) / 4)

    def bar_of_day(self, day: np.datetime64) -> int:
        return int(np.datetime64(day, "D").astype(np.int64)) * 1440 - self.first

    def between(self, first_day: np.datetime64, last_day: np.datetime64) -> "MinuteData":
        start = max(self.bar_of_day(first_day), 0)
        stop = min(self.bar_of_day(last_day) + 1440, self.size)
        if stop <= start:
            raise ValueError("No minutes in this window.")
        cut = slice(start, stop)
        return replace(
            self,
            first=self.first + start,
            open=self.open[cut],
            high=self.high[cut],
            low=self.low[cut],
            close=self.close[cut],
            volume=self.volume[cut],
        )

    def recent_volume(self, minutes: int) -> np.ndarray:
        units = np.concatenate(([0], np.cumsum(np.rint(self.volume * SATOSHI).astype(np.int64))))
        bars = np.arange(self.size)
        begin = np.maximum(bars - minutes, 0)
        return (units[bars] - units[begin]) / (SATOSHI * float(minutes))
