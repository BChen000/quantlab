from __future__ import annotations

from typing import Iterable

import numpy as np

from ..data.market import MarketData
from ..data.minutes import MinuteData
from .orders import Fill, Liquidity

SLACK = 1e-9


def _mean_before(volume: np.ndarray, count: int, step: int = 250_000) -> np.ndarray:
    out = np.zeros(len(volume))
    windows = np.lib.stride_tricks.sliding_window_view(np.concatenate((np.zeros(count), volume)), count)
    for first in range(0, len(volume), step):
        out[first : first + step] = windows[first : first + step][: len(volume) - first].sum(axis=1) / count
    return out


def volume_limit(data: MarketData, minutes: MinuteData | None, rules: Liquidity) -> np.ndarray | None:
    if rules.max_participation is None:
        return None
    if minutes is not None:
        return rules.max_participation * np.minimum(minutes.volume, _mean_before(minutes.volume, rules.flow_bars))
    factor = np.cumprod(data.split[:, 0])
    known = _mean_before(data.volume[:, 0] / factor, rules.trailing_days) * factor
    known[: rules.trailing_days] = 0.0
    return rules.max_participation * known


class VolumeAudit:
    def __init__(self) -> None:
        self.paths = 0
        self.fills = 0
        self.largest = 0.0

    def check(self, fills: Iterable[Fill], limit: np.ndarray | None) -> dict[str, float]:
        parts = [f for f in fills if len(f.bars)]
        if limit is None or not parts:
            return {"fills": 0, "bars_with_several_fills": 0, "largest_share_of_limit": 0.0}
        bars = np.concatenate([f.bars for f in parts])
        amounts = np.abs(np.concatenate([f.quantity for f in parts]))
        used, where, count = np.unique(bars, return_inverse=True, return_counts=True)
        total = np.bincount(where, weights=amounts)
        if (limit[used] <= 0).any():
            raise RuntimeError("An order filled in a minute without any volume to share.")
        share = float((total / limit[used]).max())
        if share > 1 + SLACK:
            raise RuntimeError(f"The orders of one minute took {share:.3f} times the account's volume limit.")
        self.paths += 1
        self.fills += len(bars)
        self.largest = max(self.largest, share)
        return {
            "fills": int(len(bars)),
            "bars_with_several_fills": int((count > 1).sum()),
            "largest_share_of_limit": share,
        }
