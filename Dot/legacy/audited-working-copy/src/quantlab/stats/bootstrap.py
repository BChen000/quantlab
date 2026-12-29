from __future__ import annotations

from typing import Any, Callable, Iterator

import numpy as np


def politis_white_block(series: np.ndarray) -> float:
    x = np.asarray(series, dtype=float) - np.mean(series)
    size = len(x)
    if size < 10 or x.std() < 1e-14:
        return 1.0
    quiet = max(5, int(np.log10(size)))
    limit = int(np.ceil(np.sqrt(size))) + quiet
    longest = np.ceil(min(3 * np.sqrt(size), size / 3))
    covariance = np.array([x[lag:] @ x[: size - lag] / size for lag in range(limit + 1)])
    correlation = np.abs(covariance[1:] / covariance[0])
    threshold = 2 * np.sqrt(np.log10(size) / size)
    first = None
    for lag in range(1, limit - quiet + 1):
        if (correlation[lag - 1 : lag - 1 + quiet] < threshold).all():
            first = lag
            break
    if first is None:
        significant = np.flatnonzero(correlation > threshold) + 1
        first = int(significant.max()) if len(significant) else 1
    window = min(2 * max(first, 1), limit)
    lags = np.arange(-window, window + 1)
    ratio = np.abs(lags) / window
    taper = np.where(ratio <= 0.5, 1.0, 2 * (1 - ratio))
    values = covariance[np.abs(lags)]
    spectrum = (taper * values).sum()
    curvature = (taper * np.abs(lags) * values).sum()
    if spectrum <= 0:
        return 1.0
    block = (2 * curvature**2 / (2 * spectrum**2)) ** (1 / 3) * size ** (1 / 3)
    return float(np.clip(block, 1.0, longest))


def choose_block(columns: np.ndarray, floor: float) -> float:
    candidates = [floor]
    for column in columns.T:
        candidates.append(politis_white_block(column))
        candidates.append(politis_white_block(column**2))
    return float(max(candidates))


def stationary_indices(
    size: int, reps: int, mean_block: float, rng: np.random.Generator, batch: int = 500
) -> Iterator[np.ndarray]:
    restart_probability = 1.0 / max(mean_block, 1.0)
    done = 0
    clock = np.arange(size)
    while done < reps:
        count = min(batch, reps - done)
        restart = rng.random((count, size)) < restart_probability
        restart[:, 0] = True
        starts = rng.integers(0, size, size=(count, size))
        last = np.maximum.accumulate(np.where(restart, clock, 0), axis=1)
        origin = np.take_along_axis(starts, last, axis=1)
        yield (origin + clock - last) % size
        done += count


def bootstrap_distribution(
    columns: np.ndarray,
    statistic: Callable[[np.ndarray], np.ndarray],
    reps: int,
    mean_block: float,
    seed: int,
) -> np.ndarray:
    rng = np.random.default_rng(seed)
    parts = [
        statistic(columns[index]) for index in stationary_indices(len(columns), reps, mean_block, rng)
    ]
    return np.concatenate(parts, axis=0)


def paired_statistics(periods: float) -> tuple[tuple[str, ...], Callable[[np.ndarray], np.ndarray]]:
    names = (
        "strategy_cagr",
        "strategy_sharpe",
        "strategy_max_drawdown",
        "benchmark_cagr",
        "benchmark_sharpe",
        "benchmark_max_drawdown",
        "cagr_difference",
        "sharpe_difference",
        "max_drawdown_difference",
        "volatility_difference",
    )

    def compute(sample: np.ndarray) -> np.ndarray:
        strategy, benchmark, cash = sample[..., 0], sample[..., 1], sample[..., 2]
        blocks = []
        spreads = []
        for total in (strategy, benchmark):
            log_growth = np.log1p(total)
            cagr = np.expm1(log_growth.mean(axis=1) * periods)
            excess = total - cash
            spread = excess.std(axis=1, ddof=1)
            ratio = excess.mean(axis=1) / spread * np.sqrt(periods)
            path = np.cumsum(log_growth, axis=1)
            path = np.concatenate((np.zeros((len(path), 1)), path), axis=1)
            depth = np.expm1((path - np.maximum.accumulate(path, axis=1)).min(axis=1))
            blocks.extend((cagr, ratio, depth))
            spreads.append(total.std(axis=1, ddof=1) * np.sqrt(periods))
        return np.column_stack(
            (
                *blocks,
                blocks[0] - blocks[3],
                blocks[1] - blocks[4],
                blocks[2] - blocks[5],
                spreads[0] - spreads[1],
            )
        )

    return names, compute


def paired_bootstrap(
    strategy: np.ndarray,
    benchmark: np.ndarray,
    cash: np.ndarray,
    periods: float,
    reps: int,
    mean_block: float,
    seed: int,
    level: float = 0.95,
) -> dict[str, Any]:
    names, compute = paired_statistics(periods)
    columns = np.column_stack((strategy, benchmark, cash))
    observed = compute(columns[None])[0]
    draws = bootstrap_distribution(columns, compute, reps, mean_block, seed)
    tail = (1 - level) / 2
    low, high = np.quantile(draws, [tail, 1 - tail], axis=0)
    return {
        "mean_block_periods": float(mean_block),
        "reps": int(reps),
        "level": level,
        "estimates": {
            name: {
                "observed": float(observed[k]),
                "low": float(low[k]),
                "high": float(high[k]),
                "share_above_zero": float((draws[:, k] > 0).mean()),
            }
            for k, name in enumerate(names)
        },
    }
