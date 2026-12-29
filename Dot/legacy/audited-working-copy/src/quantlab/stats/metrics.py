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



def guarded_regression(
    outcome: np.ndarray, regressors: np.ndarray, lags: int, coefficient: int
) -> dict[str, Any]:
    y, x = np.asarray(outcome, dtype=float), np.asarray(regressors, dtype=float)
    def unavailable(reason: str, beta: np.ndarray | None = None) -> dict[str, Any]:
        return {"coefficients": None if beta is None else beta.tolist(),
                "standard_error": None, "t_stat": None, "p_value": None, "reason": reason}
    if y.ndim != 1 or x.ndim != 2 or len(y) != len(x) or len(y) <= x.shape[1]:
        return unavailable("unaligned_or_insufficient_observations")
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        return unavailable("nonfinite_observations")
    if np.linalg.matrix_rank(x) < x.shape[1]:
        return unavailable("rank_deficient_design")
    stable_beta = np.linalg.lstsq(x, y, rcond=None)[0]
    fitted = x @ stable_beta
    residual_rms = np.linalg.norm(y - fitted) / np.sqrt(len(y))
    scale = max(float(np.max(np.abs(y))), float(np.max(np.abs(fitted))))
    if not np.isfinite(residual_rms) or not np.isfinite(scale):
        return unavailable("numerically_unresolved_fit")
    if residual_rms <= 64 * np.finfo(float).eps * scale:
        return unavailable("zero_or_numerically_unresolved_residual_variance", stable_beta)
    try:
        beta, error = newey_west(y, x, min(lags, len(y) - 1))
    except np.linalg.LinAlgError:
        return unavailable("numerically_singular_design", stable_beta)
    if not np.isfinite(beta).all():
        return unavailable("numerically_unresolved_fit")
    se = float(error[coefficient])
    if not np.isfinite(se) or se <= 0:
        return unavailable("invalid_standard_error", beta)
    t = float(beta[coefficient] / se)
    if not np.isfinite(t):
        return unavailable("nonfinite_test_statistic", beta)
    return {"coefficients": beta.tolist(), "standard_error": se, "t_stat": t,
            "p_value": float(2 * stats.norm.sf(abs(t))), "reason": None}


def benchmark_regression(result: BacktestResult, benchmark: BacktestResult, periods: float) -> dict[str, Any]:
    dates, other = result.dates, benchmark.dates
    # Each return describes a complete interval between consecutive dates. A date-only
    # inner join would silently compare unlike intervals after a missing observation.
    aligned = (
        len(dates) == len(other) and len(dates) > 2
        and not np.isnat(dates).any() and not np.isnat(other).any()
        and np.all(dates[1:] > dates[:-1]) and np.all(other[1:] > other[:-1])
        and np.array_equal(dates, other)
    )
    if not aligned:
        return {"beta": None, "alpha_per_year": None, "alpha_t_stat": None,
                "alpha_standard_error": None, "alpha_p_value": None,
                "alpha_inference_reason": "unaligned_or_nonunique_return_intervals"}
    excess = result.excess_returns
    design = np.column_stack((np.ones(len(excess)), benchmark.excess_returns))
    lags = int(np.ceil(1.3 * np.sqrt(len(excess))))
    fit = guarded_regression(excess, design, lags, 0)
    beta = fit["coefficients"]
    return {"beta": None if beta is None else float(beta[1]),
            "alpha_per_year": None if beta is None else float(beta[0] * periods),
            "alpha_t_stat": fit["t_stat"], "alpha_standard_error": fit["standard_error"],
            "alpha_p_value": fit["p_value"], "alpha_inference_reason": fit["reason"]}

def summarize(
    result: BacktestResult, periods: float, benchmark: BacktestResult | None = None
) -> dict[str, Any]:
    years = (result.dates[-1] - result.dates[0]).astype("timedelta64[D]").astype(int) / 365.25
    returns = result.returns
    excess = result.excess_returns
    path = drawdown_path(result.equity)
    growth = result.equity[-1] / result.equity[0]
    invested = result.exposure.sum(axis=1)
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
        out.update(benchmark_regression(result, benchmark, periods))
    return out
