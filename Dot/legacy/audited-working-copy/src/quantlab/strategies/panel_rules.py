from __future__ import annotations

from typing import Any

import numpy as np

from ..data.market import MarketData


def past_residuals(window: np.ndarray, components: int) -> np.ndarray:
    scaled = (window - window.mean(axis=0)) / window.std(axis=0, ddof=1)
    if components == 0:
        return scaled
    _, vectors = np.linalg.eigh(scaled.T @ scaled / (len(window) - 1))
    kept = vectors[:, -components:]
    return scaled - scaled @ kept @ kept.T


def residual_momentum(data: MarketData, params: dict[str, Any]) -> np.ndarray:
    count = data.close.shape[1]
    window, components = int(params["window_months"]), int(params["components"])
    formation, skip, picks = int(params["formation_months"]), int(params["skip_months"]), int(params["picks"])
    if picks >= count or components >= count or skip >= formation or formation > window:
        raise ValueError("The rule asks for more assets, components or months than there are.")
    targets = np.full(data.close.shape, np.nan)
    rows = np.flatnonzero(data.is_month_end)
    level = data.total_return_index()[rows]
    returns = level[1:] / level[:-1] - 1
    part = slice(window - formation, window - skip)
    for last in range(window, len(returns) + 1):
        seen = returns[last - window : last]
        if params["score"] == "residual":
            kept = past_residuals(seen, components)[part]
            score = kept.sum(axis=0) / kept.std(axis=0, ddof=1)
        else:
            kept = np.log1p(seen)[part]
            score = kept.sum(axis=0)
            if params["score"] == "scaled":
                score = score / kept.std(axis=0, ddof=1)
        if params["direction"] == "reversal":
            score = -score
        chosen = np.argsort(-score, kind="stable")[:picks]
        weights = np.zeros(count)
        weights[chosen] = 1.0 / picks
        targets[rows[last]] = weights
    return targets
