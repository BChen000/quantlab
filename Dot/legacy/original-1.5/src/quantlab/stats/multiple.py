from __future__ import annotations

from typing import Any

import numpy as np

from .sharpe_test import sharpe_difference_and_error, sharpe_difference_and_gradient


def bonferroni(p: np.ndarray) -> np.ndarray:
    return np.minimum(np.asarray(p, dtype=float) * len(p), 1.0)


def holm(p: np.ndarray) -> np.ndarray:
    p = np.asarray(p, dtype=float)
    order = np.argsort(p)
    scaled = np.maximum.accumulate(p[order] * (len(p) - np.arange(len(p))))
    out = np.empty_like(p)
    out[order] = np.minimum(scaled, 1.0)
    return out


def benjamini_hochberg(p: np.ndarray, any_dependence: bool = False) -> np.ndarray:
    p = np.asarray(p, dtype=float)
    size = len(p)
    factor = (1 / np.arange(1, size + 1)).sum() if any_dependence else 1.0
    order = np.argsort(p)
    scaled = p[order] * size * factor / np.arange(1, size + 1)
    adjusted = np.minimum.accumulate(scaled[::-1])[::-1]
    out = np.empty_like(p)
    out[order] = np.minimum(adjusted, 1.0)
    return out


def _circular_block_sums(columns: np.ndarray, block: int) -> np.ndarray:
    wrapped = np.concatenate((columns, columns[: block - 1])) if block > 1 else columns
    total = np.cumsum(np.concatenate((np.zeros((1, columns.shape[1])), wrapped)), axis=0)
    return total[block:] - total[:-block]


def best_sharpe_test(
    variants: np.ndarray, benchmark: np.ndarray, reps: int, mean_block: float, seed: int
) -> dict[str, Any]:
    size, count = variants.shape
    block = int(np.clip(round(mean_block), 1, size // 4))
    pieces = [sharpe_difference_and_error(v, benchmark) for v in variants.T]
    observed = np.array([p[0] for p in pieces])
    error = np.array([p[1] for p in pieces])
    usable = error > 1e-12
    variants, observed, error = variants[:, usable], observed[usable], error[usable]
    ratio = observed / error
    best = max(float(ratio.max()), 0.0)
    clearly_worse = ratio < -np.sqrt(2 * np.log(np.log(size)))
    centres = {
        "p_value": np.where(clearly_worse, 0.0, observed),
        "p_value_reality_check": observed,
    }
    columns = np.column_stack((variants, benchmark))
    sums = _circular_block_sums(np.column_stack((columns, columns**2)), block)
    width = columns.shape[1]
    blocks = size // block
    used = blocks * block
    exceed = {name: 0 for name in centres}
    rng = np.random.default_rng(seed)
    done = 0
    while done < reps:
        batch = min(250, reps - done)
        drawn = sums[rng.integers(0, size, size=(batch, blocks))]
        means = drawn.sum(axis=1) / used
        first = means[:, : width - 1]
        square = means[:, width : 2 * width - 1]
        moments = np.stack(
            (
                first,
                np.broadcast_to(means[:, width - 1 : width], first.shape),
                square,
                np.broadcast_to(means[:, 2 * width - 1 :], first.shape),
            ),
            axis=-1,
        )
        gap, slope = sharpe_difference_and_gradient(moments)
        centred = drawn - block * means[:, None, :]
        projected = (
            centred[:, :, : width - 1] * slope[:, None, :, 0]
            + centred[:, :, width - 1 : width] * slope[:, None, :, 1]
            + centred[:, :, width : 2 * width - 1] * slope[:, None, :, 2]
            + centred[:, :, 2 * width - 1 :] * slope[:, None, :, 3]
        )
        drawn_error = np.sqrt((projected**2).sum(axis=1)) / used
        for name, centre in centres.items():
            top = np.maximum(((gap - centre) / drawn_error).max(axis=1), 0.0)
            exceed[name] += int((top >= best).sum())
        done += batch
    return {
        "variants": int(count),
        "best_t_stat": best,
        **{name: float((hits + 1) / (reps + 1)) for name, hits in exceed.items()},
        "block_periods": block,
        "reps": int(reps),
    }
