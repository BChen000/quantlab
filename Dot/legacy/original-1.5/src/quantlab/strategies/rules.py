from __future__ import annotations

from typing import Any

import numpy as np

from ..data.market import MarketData


def _schedule(data: MarketData, offset_days: int) -> np.ndarray:
    return np.flatnonzero(data.after_month_end == offset_days)


def moving_average_timing(data: MarketData, params: dict[str, Any]) -> np.ndarray:
    lookback = int(params["lookback_months"])
    offset = int(params.get("offset_days", 0))
    basis = params.get("signal_price", "total_return")
    index = data.total_return_index() if basis == "total_return" else data.price_index()
    targets = np.full(data.close.shape, np.nan)
    rows = _schedule(data, offset)
    if len(rows) < lookback:
        return targets
    sampled = index[rows]
    windows = np.lib.stride_tricks.sliding_window_view(sampled, lookback, axis=0)
    average = windows.mean(axis=-1)
    latest = sampled[lookback - 1 :]
    with np.errstate(invalid="ignore"):
        invested = latest > average
    targets[rows[lookback - 1 :]] = invested / data.close.shape[1]
    return targets


def fixed_mix(data: MarketData, params: dict[str, Any]) -> np.ndarray:
    weights = np.asarray(params["weights"], dtype=float)
    targets = np.full(data.close.shape, np.nan)
    targets[_schedule(data, int(params.get("offset_days", 0)))] = weights
    return targets
