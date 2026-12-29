from __future__ import annotations

from typing import Any

import numpy as np
from scipy import stats

from ..engine.types import BacktestResult


def sharpe(excess: np.ndarray, periods: float) -> float:
    spread = excess.std(ddof=1)
    return float(excess.mean() / spread * np.sqrt(periods)) if spread > 1e-14 else 0.0


def sortino(excess: np.ndarray, periods: float) -> float:
    downside = np.sqrt(np.mean(np.minimum(excess, 0.0) ** 2))
    return float(excess.mean() / downside * np.sqrt(periods)) if downside > 1e-14 else 0.0


def drawdown_path(equity: np.ndarray) -> np.ndarray:
    return equity / np.maximum.accumulate(equity) - 1


def longest_underwater_days(dates: np.ndarray, equity: np.ndarray) -> int:
    at_peak = equity >= np.maximum.accumulate(equity)
    peaks = dates[at_peak]
    stops = np.append(peaks, dates[-1])
    return int(np.diff(stops).astype("timedelta64[D]").astype(int).max(initial=0))


def newey_west(outcome: np.ndarray, regressors: np.ndarray, lags: int) -> tuple[np.ndarray, np.ndarray]:
    inverse = np.linalg.inv(regressors.T @ regressors)
    beta = inverse @ regressors.T @ outcome
    scores = regressors * (outcome - regressors @ beta)[:, None]
    middle = scores.T @ scores
    for lag in range(1, lags + 1):
        cross = scores[lag:].T @ scores[:-lag]
        middle += (1 - lag / (lags + 1)) * (cross + cross.T)
    size, width = regressors.shape
    covariance = inverse @ middle @ inverse * size / (size - width)
    return beta, np.sqrt(np.diag(covariance))


def summarize(
    result: BacktestResult, periods: float, benchmark: BacktestResult | None = None
) -> dict[str, Any]:
    years = (result.dates[-1] - result.dates[0]).astype("timedelta64[D]").astype(int) / 365.25
    returns = result.returns
    excess = result.excess_returns
    path = drawdown_path(result.equity)
    growth = result.equity[-1] / result.equity[0]
    invested = result.weights.sum(axis=1)
    exposed = invested[1:]
    held = exposed > 1e-9
    trough = int(path.argmin())
    out: dict[str, Any] = {
        "years": float(years),
        "final_value_of_1": float(growth),
        "cagr": float(growth ** (1 / years) - 1),
        "volatility": float(returns.std(ddof=1) * np.sqrt(periods)),
        "sharpe": sharpe(excess, periods),
        "sortino": sortino(excess, periods),
        "max_drawdown": float(path.min()),
        "max_drawdown_date": str(result.dates[trough]),
        "longest_underwater_days": longest_underwater_days(result.dates, result.equity),
        "calmar": float((growth ** (1 / years) - 1) / -path.min()) if path.min() < 0 else None,
        "average_exposure": float(exposed.mean()),
        "time_in_market": float(held.mean()),
        "turnover_one_way_per_year": float(result.traded.sum() / 2 / years),
        "trades": int((result.traded > 1e-9).sum()),
        "cost_drag_per_year": float(-np.log1p(-result.costs).sum() / years),
        "skew": float(stats.skew(excess)),
        "kurtosis": float(stats.kurtosis(excess, fisher=False)),
        "worst_period": float(returns.min()),
        "expected_shortfall_5pct": float(np.sort(returns)[: max(1, int(0.05 * len(returns)))].mean()),
    }
    if benchmark is not None:
        design = np.column_stack((np.ones(len(excess)), benchmark.excess_returns))
        lags = int(np.ceil(1.3 * np.sqrt(len(excess))))
        beta, error = newey_west(excess, design, lags)
        out["beta"] = float(beta[1])
        out["alpha_per_year"] = float(beta[0] * periods)
        out["alpha_t_stat"] = float(beta[0] / error[0])
    return out
