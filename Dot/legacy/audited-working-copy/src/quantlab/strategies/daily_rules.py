from __future__ import annotations

import hashlib
import struct
from typing import Any

import numpy as np
from scipy.signal import find_peaks
from scipy.special import gammaln

from ..data.market import MarketData

GRID = 200
_LEVELS: dict[bytes, tuple[float, ...]] = {}
_LEVELS_LIMIT = 400_000


def _single(data: MarketData) -> None:
    if data.close.shape[1] != 1:
        raise ValueError("This rule trades one asset.")


def _needs_open(data: MarketData) -> None:
    if data.open is None:
        raise ValueError("This rule needs opening prices.")


def _previous_extreme(values: np.ndarray, count: int, largest: bool) -> np.ndarray:
    out = np.full(len(values), np.nan)
    if len(values) > count:
        windows = np.lib.stride_tricks.sliding_window_view(values[:-1], count)
        out[count:] = windows.max(axis=1) if largest else windows.min(axis=1)
    return out


def opening_low_rebound(data: MarketData, params: dict[str, Any]) -> np.ndarray:
    _single(data)
    _needs_open(data)
    before = int(params["sessions"]) - 1
    opens = data.adjusted("open")[:, 0]
    closes = data.adjusted("close")[:, 0]
    if params["low_rule"] == "none":
        floor = np.where(np.arange(len(opens)) >= before, np.inf, np.nan)
    elif params["low_rule"] == "prior_lows":
        if data.low is None:
            raise ValueError("The prior_lows version needs daily lows.")
        floor = _previous_extreme(data.adjusted("low")[:, 0], before, largest=False)
    else:
        floor = _previous_extreme(opens, before, largest=False)
    with np.errstate(invalid="ignore"):
        hit = (opens < floor) & (closes < opens)
    return np.where(np.isnan(floor), np.nan, hit.astype(float))[:, None]


def down_streak(data: MarketData, params: dict[str, Any]) -> np.ndarray:
    _single(data)
    length = int(params["length"])
    closes = data.adjusted("close")[:, 0]
    out = np.full(len(closes), np.nan)
    if len(closes) <= length:
        return out[:, None]
    if length == 0:
        out[:] = 1.0
        return out[:, None]
    falls = (closes[1:] < closes[:-1]).astype(float)
    out[length:] = np.lib.stride_tricks.sliding_window_view(falls, length).min(axis=1)
    return out[:, None]


def horizon_timing(data: MarketData, params: dict[str, Any]) -> np.ndarray:
    _single(data)
    horizon = int(params["horizon_months"])
    fewest = int(params["minimum_pairs"])
    targets = np.full(data.close.shape, np.nan)
    rows = np.flatnonzero(data.is_month_end)
    level = np.log(data.total_return_index()[rows, 0])
    if len(level) <= 2 * horizon:
        return targets
    change = level[horizon:] - level[:-horizon]
    known = change[:-horizon]
    later = change[horizon:]
    count = np.arange(1, len(known) + 1, dtype=float)
    mean_x = np.cumsum(known) / count
    mean_y = np.cumsum(later) / count
    covariance = np.cumsum(known * later) / count - mean_x * mean_y
    latest = change[horizon:]
    at = rows[2 * horizon :]
    if params["mode"] == "learned":
        score = covariance * latest
    elif params["mode"] == "momentum":
        score = latest
    else:
        score = -latest
    usable = count >= fewest
    targets[at[usable], 0] = (score[usable] > 0).astype(float)
    return targets


def _true_range(data: MarketData) -> np.ndarray:
    close = np.log(data.adjusted("close")[:, 0])
    out = np.full(len(close), np.nan)
    if data.high is None or data.low is None:
        out[1:] = np.abs(np.diff(close))
        return out
    high = np.log(data.adjusted("high")[:, 0])
    low = np.log(data.adjusted("low")[:, 0])
    out[1:] = np.maximum(high[1:], close[:-1]) - np.minimum(low[1:], close[:-1])
    return out


def density_peaks(
    window: np.ndarray, average_range: float, params: dict[str, Any]
) -> tuple[float, ...]:
    settings = struct.pack(
        "<ddd?",
        average_range * params["range_multiple"],
        params["prominence"],
        params["oldest_weight"],
        params["bandwidth"] == "scaled",
    )
    key = hashlib.blake2b(window.tobytes() + settings, digest_size=16).digest()
    if key in _LEVELS:
        return _LEVELS[key]
    first = float(params["oldest_weight"])
    weights = first + np.arange(len(window)) * (1.0 - first) / len(window)
    weights = weights / weights.sum()
    lowest, highest = float(window.min()), float(window.max())
    width = average_range * params["range_multiple"]
    if params["bandwidth"] == "scaled":
        centre = float((weights * window).sum())
        spread = float((weights * (window - centre) ** 2).sum() / (1 - (weights**2).sum()))
        width *= np.sqrt(spread)
    if not (highest > lowest and width > 0):
        levels: tuple[float, ...] = ()
    else:
        grid = lowest + (highest - lowest) / GRID * np.arange(GRID)
        density = np.exp(-0.5 * ((grid[:, None] - window[None, :]) / width) ** 2) @ weights
        peaks, _ = find_peaks(density, prominence=density.max() * params["prominence"])
        levels = tuple(float(grid[p]) for p in peaks)
    if len(_LEVELS) >= _LEVELS_LIMIT:
        _LEVELS.clear()
    _LEVELS[key] = levels
    return levels


def _crossing(close: np.ndarray, ranges: np.ndarray, row: int, params: dict[str, Any]) -> int:
    lookback = int(params["lookback_days"])
    window = close[row - lookback : row]
    levels = density_peaks(window, float(ranges[row - lookback : row].mean()), params)
    before, now = close[row - 1], close[row]
    if any(before <= level < now for level in levels):
        return 1
    if any(before >= level > now for level in levels):
        return -1
    return 0


def level_events(data: MarketData, params: dict[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    _single(data)
    if data.high is None or data.low is None:
        raise ValueError("Failed approaches need daily highs and lows.")
    lookback = int(params["lookback_days"])
    close = np.log(data.adjusted("close")[:, 0])
    high, low = np.log(data.adjusted("high")[:, 0]), np.log(data.adjusted("low")[:, 0])
    ranges = _true_range(data)
    crossed, failed = np.zeros(len(close), dtype=int), np.zeros(len(close), dtype=int)
    for row in range(lookback + 1, len(close)):
        window = close[row - lookback : row]
        levels = density_peaks(window, float(ranges[row - lookback : row].mean()), params)
        before, now = close[row - 1], close[row]
        crossed[row] = _crossing(close, ranges, row, params)
        if crossed[row]:
            continue
        above = any(before < level and high[row] >= level and now <= level for level in levels)
        below = any(before > level and low[row] <= level and now >= level for level in levels)
        failed[row] = int(above) - int(below)
    return crossed, failed


def level_event_hold(data: MarketData, params: dict[str, Any]) -> np.ndarray:
    crossed, failed = level_events(data, params)
    seen = (crossed if params["event"] == "crossing" else failed) > 0
    hold, first = int(params["hold_days"]), int(params["lookback_days"]) + 1
    recent = np.convolve(seen.astype(float), np.ones(hold))[: data.rows] > 0.5
    targets = np.full(data.close.shape, np.nan)
    targets[first:, 0] = recent[first:]
    return targets


def _expected_range(size: int) -> float:
    steps = np.arange(1, size)
    start = np.exp(gammaln((size - 1) / 2) - gammaln(size / 2)) / np.sqrt(np.pi)
    return float(start * np.sqrt((size - steps) / steps).sum())


def hurst(values: np.ndarray) -> float:
    sizes = [n for n in (8, 16, 32, 64, 128, 256) if 2 * n <= len(values)]
    if len(sizes) < 3:
        raise ValueError("The Hurst estimate needs at least 64 values.")
    found, expected = [], []
    for size in sizes:
        blocks = values[len(values) % size :].reshape(-1, size)
        centred = blocks - blocks.mean(axis=1, keepdims=True)
        path = np.cumsum(centred, axis=1)
        width = np.maximum(path.max(axis=1), 0) - np.minimum(path.min(axis=1), 0)
        found.append(np.log((width / centred.std(axis=1)).mean()))
        expected.append(np.log(_expected_range(size)))
    return 0.5 + float(np.polyfit(np.log(sizes), np.array(found) - np.array(expected), 1)[0])


def lag_one(values: np.ndarray) -> float:
    centred = values - values.mean()
    return float(centred[1:] @ centred[:-1] / (centred @ centred) + 1 / len(values))


def persistence_switch(data: MarketData, params: dict[str, Any]) -> np.ndarray:
    _single(data)
    window, horizon = int(params["window_days"]), int(params["horizon_months"])
    index = np.log(data.total_return_index()[:, 0])
    moves = np.diff(index)
    rows = np.flatnonzero(data.is_month_end)
    targets = np.full(data.close.shape, np.nan)
    for number in range(horizon, len(rows)):
        row = rows[number]
        if row < window:
            continue
        rising = index[row] > index[rows[number - horizon]]
        if params["filter"] in ("hurst", "autocorrelation"):
            seen = moves[row - window : row]
            persistent = hurst(seen) > 0.5 if params["filter"] == "hurst" else lag_one(seen) > 0
        else:
            persistent = params["filter"] == "always_momentum"
        targets[row, 0] = float(rising == persistent)
    return targets


def density_levels_shifted(data: MarketData, params: dict[str, Any]) -> np.ndarray:
    _single(data)
    lookback, shift = int(params["lookback_days"]), int(params["level_shift"])
    close = np.log(data.adjusted("close")[:, 0])
    ranges = _true_range(data)
    targets = np.full(data.close.shape, np.nan)
    state = 0.0
    for row in range(lookback + 1, len(close)):
        window = close[row - lookback : row]
        levels = density_peaks(window, float(ranges[row - lookback : row].mean()), params)
        if levels:
            lowest = float(window.min())
            step = (float(window.max()) - lowest) / GRID
            moved = [lowest + step * ((round((level - lowest) / step) + shift) % GRID) for level in levels]
            before, now = close[row - 1], close[row]
            if any(before <= level < now for level in moved):
                state = 1.0
            elif any(before >= level > now for level in moved):
                state = 0.0
        targets[row, 0] = state
    return targets


def opening_range(data: MarketData, params: dict[str, Any]) -> np.ndarray:
    raise ValueError("Opening-range rules need the order engine and minute prices.")


def density_breakout(data: MarketData, params: dict[str, Any]) -> np.ndarray:
    _single(data)
    close = np.log(data.adjusted("close")[:, 0])
    ranges = _true_range(data)
    targets = np.full(data.close.shape, np.nan)
    state = 0.0
    for row in range(int(params["lookback_days"]) + 1, len(close)):
        move = _crossing(close, ranges, row, params)
        if move:
            state = float(move > 0)
        targets[row, 0] = state
    return targets


def density_breakout_latest(data: MarketData, params: dict[str, Any]) -> np.ndarray:
    _single(data)
    first = int(params["lookback_days"]) + 1
    if data.rows <= first:
        return np.array([np.nan])
    close = np.log(data.adjusted("close")[:, 0])
    ranges = _true_range(data)
    for row in range(len(close) - 1, first - 1, -1):
        move = _crossing(close, ranges, row, params)
        if move:
            return np.array([float(move > 0)])
    return np.array([0.0])


def channel_breakout(data: MarketData, params: dict[str, Any]) -> np.ndarray:
    _single(data)
    days = int(params["days"])
    close = data.adjusted("close")[:, 0]
    top = _previous_extreme(close, days, largest=True)
    bottom = _previous_extreme(close, days, largest=False)
    with np.errstate(invalid="ignore"):
        move = np.where(close > top, 1, np.where(close < bottom, -1, 0))
    last = np.maximum.accumulate(np.where(move != 0, np.arange(len(close)), -1))
    held = np.where(last >= 0, move[np.maximum(last, 0)] > 0, False).astype(float)
    return np.where(np.isnan(top), np.nan, held)[:, None]
