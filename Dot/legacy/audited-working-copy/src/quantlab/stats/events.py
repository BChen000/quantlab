from __future__ import annotations

from typing import Any

import numpy as np

from .metrics import guarded_regression


def _contrast(sums: np.ndarray, paired: bool) -> np.ndarray:
    first = sums[..., 1] / sums[..., 0]
    return first - sums[..., 3] / sums[..., 2] if paired else first


def _spread(blocks: np.ndarray, paired: bool, length: int, size: int) -> np.ndarray:
    total = blocks.sum(axis=-2)
    scale = blocks.shape[-2] * length
    pieces = 0.0
    for column in (0, 2) if paired else (0,):
        mean = total[..., column + 1] / total[..., column]
        share = total[..., column] / scale
        part = (blocks[..., column + 1] - mean[..., None] * blocks[..., column]) / share[..., None]
        pieces = pieces + part if column == 0 else pieces - part
    return np.sqrt((pieces**2).mean(axis=-1) / length / size)


def event_contrast(
    outcome: np.ndarray,
    first: np.ndarray,
    second: np.ndarray | None,
    block: int,
    reps: int,
    seed: int,
    alpha: float = 0.05,
) -> dict[str, Any]:
    size = len(outcome)
    block = int(np.clip(block, 1, size // 4))
    paired = second is not None
    groups = (first, second) if paired else (first, np.zeros(size, dtype=bool))
    columns = np.column_stack([c for g in groups for c in (g.astype(float), np.where(g, outcome, 0.0))])
    if min(int(g.sum()) for g in groups[: 1 + paired]) < 10:
        raise ValueError("Fewer than 10 events of one kind.")
    path = np.concatenate((np.zeros((1, 4)), np.cumsum(np.vstack((columns, columns[: block - 1])), axis=0)))
    every = path[block:] - path[:-block]
    whole = columns.sum(axis=0)
    estimate = float(_contrast(whole, paired))
    centre = whole / size
    parts = (every[:, 1] - whole[1] / whole[0] * every[:, 0]) / centre[0]
    if paired:
        parts = parts - (every[:, 3] - whole[3] / whole[2] * every[:, 2]) / centre[2]
    error = float(np.sqrt((parts**2).mean() / block / size))
    observed = estimate / error
    count = size // block
    rng = np.random.default_rng(seed)
    draws: list[np.ndarray] = []
    found = 0
    while found < reps:
        picked = every[rng.integers(0, size, size=(min(1000, reps), count))]
        sums = picked.sum(axis=1)
        usable = (sums[:, 0] > 0) & ((sums[:, 2] > 0) | (not paired))
        picked, sums = picked[usable], sums[usable]
        spread = _spread(picked, paired, block, count * block)
        fine = spread > 1e-15
        draws.append((_contrast(sums, paired)[fine] - estimate) / spread[fine])
        found += int(fine.sum())
    values = np.concatenate(draws)[:reps]
    wide = float(np.quantile(np.abs(values), 1 - alpha))
    return {
        "difference": estimate,
        "first_average": float(whole[1] / whole[0]),
        "second_average": float(whole[3] / whole[2]) if paired else None,
        "first_events": int(whole[0]),
        "second_events": int(whole[2]) if paired else None,
        "alpha": alpha,
        "level": 1 - alpha,
        "tail": "two-sided, symmetric",
        "periods_used": int(size),
        "standard_error": error,
        "t_stat": observed,
        "p_value": float((1 + (np.abs(values) >= abs(observed)).sum()) / (reps + 1)),
        "p_value_greater": float((1 + (values >= observed).sum()) / (reps + 1)),
        "p_value_less": float((1 + (values <= observed).sum()) / (reps + 1)),
        "low": estimate - wide * error,
        "high": estimate + wide * error,
        "block_periods": block,
        "reps": reps,
    }


def adjusted_difference(
    outcome: np.ndarray, first: np.ndarray, second: np.ndarray, controls: np.ndarray, lags: int
) -> dict[str, Any]:
    active = first | second
    centred = controls - controls[active].mean(axis=0)
    regressors = np.column_stack((np.ones(len(outcome)), first, centred)) * active[:, None]
    fit = guarded_regression(np.where(active, outcome, 0.0), regressors, lags, 1)
    beta = fit["coefficients"]
    return {"difference": None if beta is None else float(beta[1]),
            "standard_error": fit["standard_error"], "t_stat": fit["t_stat"],
            "p_value": fit["p_value"], "reason": fit["reason"]}
