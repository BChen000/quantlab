from __future__ import annotations

from dataclasses import replace
from typing import Any

import numpy as np

from ..data.market import MarketData
from ..strategies.registry import Decide


def audit_lookahead(
    data: MarketData, decide: Decide, params: dict[str, Any], cuts: int = 60, seed: int = 0
) -> dict[str, Any]:
    full = decide(data, params)
    rng = np.random.default_rng(seed)
    decision_rows = np.flatnonzero(~np.isnan(full).any(axis=1))
    middle = rng.choice(np.arange(1, data.rows), size=min(cuts, data.rows - 1), replace=False)
    chosen = rng.choice(decision_rows, size=min(cuts, len(decision_rows)), replace=False)
    failures = []
    for row in np.unique(np.concatenate((middle, chosen))):
        truncated = decide(data.head(row + 1), params)
        if not np.array_equal(truncated, full[: row + 1], equal_nan=True):
            failures.append(str(data.dates[row]))
    cut = data.rows // 2
    noise = np.exp(rng.normal(0, 0.5, size=data.close[cut:].shape))
    poisoned_close = data.close.copy()
    poisoned_close[cut:] *= noise
    poisoned = replace(data, close=poisoned_close)
    poison_ok = bool(np.array_equal(decide(poisoned, params)[:cut], full[:cut], equal_nan=True))
    return {
        "passed": not failures and poison_ok,
        "truncation_points_checked": int(len(np.unique(np.concatenate((middle, chosen))))),
        "truncation_failures": failures[:10],
        "future_noise_changes_past_decisions": not poison_ok,
    }


def reconcile(left: np.ndarray, right: np.ndarray, tolerance: float = 1e-9) -> dict[str, Any]:
    gap = np.abs(left / right - 1)
    return {
        "passed": bool(gap.max() <= tolerance),
        "largest_relative_gap": float(gap.max()),
        "tolerance": tolerance,
        "points": int(len(left)),
    }
