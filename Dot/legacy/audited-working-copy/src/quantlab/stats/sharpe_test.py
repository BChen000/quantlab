from __future__ import annotations

from typing import Any

import numpy as np
from scipy import stats


def _moments(first: np.ndarray, second: np.ndarray) -> np.ndarray:
    return np.stack((first, second, first**2, second**2), axis=-1)


def sharpe_difference_and_gradient(means: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    m1, m2, g1, g2 = np.moveaxis(means, -1, 0)
    v1 = g1 - m1**2
    v2 = g2 - m2**2
    difference = m1 / np.sqrt(v1) - m2 / np.sqrt(v2)
    gradient = np.stack(
        (g1 / v1**1.5, -g2 / v2**1.5, -0.5 * m1 / v1**1.5, 0.5 * m2 / v2**1.5), axis=-1
    )
    return difference, gradient


def _quadratic_spectral(u: np.ndarray) -> np.ndarray:
    out = np.ones_like(u)
    nonzero = np.abs(u) > 1e-12
    z = 6 * np.pi * u[nonzero] / 5
    out[nonzero] = 25 / (12 * np.pi**2 * u[nonzero] ** 2) * (np.sin(z) / z - np.cos(z))
    return out


def _andrews_bandwidth(centered: np.ndarray) -> float:
    size = len(centered)
    numerator = 0.0
    denominator = 0.0
    for column in centered.T:
        rho = float(column[1:] @ column[:-1] / (column[:-1] @ column[:-1]))
        rho = float(np.clip(rho, -0.97, 0.97))
        variance = float(np.mean((column[1:] - rho * column[:-1]) ** 2))
        numerator += 4 * rho**2 * variance**2 / (1 - rho) ** 8
        denominator += variance**2 / (1 - rho) ** 4
    return float(1.3221 * (numerator / denominator * size) ** 0.2)


def _long_run_covariance(centered: np.ndarray) -> np.ndarray:
    size, width = centered.shape
    bandwidth = max(_andrews_bandwidth(centered), 1e-6)
    weights = _quadratic_spectral(np.arange(1, size) / bandwidth)
    total = centered.T @ centered / size
    for lag, weight in enumerate(weights, start=1):
        if abs(weight) < 1e-6 and lag > 10 * bandwidth:
            break
        cross = centered[lag:].T @ centered[:-lag] / size
        total += weight * (cross + cross.T)
    return total * size / (size - width)


def sharpe_difference_and_error(first: np.ndarray, second: np.ndarray) -> tuple[float, float]:
    moments = _moments(first, second)
    means = moments.mean(axis=0)
    difference, gradient = sharpe_difference_and_gradient(means)
    covariance = _long_run_covariance(moments - means)
    variance = float(gradient @ covariance @ gradient) / len(moments)
    return float(difference), float(np.sqrt(max(variance, 0.0)))


def sharpe_difference_test(
    strategy_excess: np.ndarray,
    benchmark_excess: np.ndarray,
    periods: float,
    block: int,
    reps: int,
    seed: int,
    alpha: float = 0.05,
) -> dict[str, Any]:
    if not 0 < alpha < 1:
        raise ValueError("alpha must be between 0 and 1.")
    moments = _moments(strategy_excess, benchmark_excess)
    size = len(moments)
    scale = np.sqrt(periods)
    difference, error = sharpe_difference_and_error(strategy_excess, benchmark_excess)
    out = {
        "difference": float(difference * scale),
        "strategy_sharpe": float(strategy_excess.mean() / strategy_excess.std() * scale),
        "benchmark_sharpe": float(benchmark_excess.mean() / benchmark_excess.std() * scale),
        "alpha": alpha,
        "level": 1 - alpha,
        "tail": "two-sided, symmetric",
        "periods_used": int(size),
    }
    if not error > 1e-12:
        return {
            **out,
            "standard_error": 0.0,
            "t_stat": 0.0,
            "p_value_normal": 1.0,
            "p_value": 1.0,
            "p_value_greater": 1.0,
            "p_value_less": 1.0,
            "low": out["difference"],
            "high": out["difference"],
            "block_periods": int(block),
            "reps": 0,
        }
    observed = difference / error
    block = int(np.clip(block, 1, size // 4))
    blocks = size // block
    used = blocks * block
    rng = np.random.default_rng(seed)
    draws = np.empty(reps)
    empty = 0
    done = 0
    offsets = np.arange(block)
    while done < reps:
        count = min(500, reps - done)
        starts = rng.integers(0, size, size=(count, blocks))
        index = (starts[..., None] + offsets) % size
        sample = moments[index]
        sample_means = sample.mean(axis=(1, 2))
        drawn, slope = sharpe_difference_and_gradient(sample_means)
        block_sums = (sample - sample_means[:, None, None, :]).sum(axis=2) / np.sqrt(block)
        projected = np.einsum("rbk,rk->rb", block_sums, slope)
        drawn_error = np.sqrt((projected**2).mean(axis=1) / used)
        empty += int((drawn_error <= 1e-9 * error).sum())
        draws[done : done + count] = (drawn - difference) / np.maximum(drawn_error, 1e-12 * error)
        done += count
    critical = float(np.quantile(np.abs(draws), 1 - alpha))
    return {
        **out,
        "standard_error": float(error * scale),
        "t_stat": float(observed),
        "p_value_normal": float(2 * stats.norm.sf(abs(observed))),
        "p_value": float(((np.abs(draws) >= abs(observed)).sum() + 1) / (reps + 1)),
        "p_value_greater": float(((draws >= observed).sum() + 1) / (reps + 1)),
        "p_value_less": float(((draws <= observed).sum() + 1) / (reps + 1)),
        "low": float((difference - critical * error) * scale),
        "high": float((difference + critical * error) * scale),
        "block_periods": block,
        "reps": int(reps),
        **({"resamples_without_a_difference": empty / reps} if empty else {}),
    }


def power_analysis(
    standard_error: float, years: float, difference: float, alpha: float = 0.05, power: float = 0.8
) -> dict[str, float | None]:
    reach = stats.norm.isf(alpha / 2) + stats.norm.ppf(power)
    smallest = reach * standard_error
    needed = years * (smallest / abs(difference)) ** 2 if abs(difference) > 1e-9 else None
    return {
        "smallest_detectable_difference": float(smallest),
        "years_needed_for_observed_difference": None if needed is None else float(needed),
        "years_available": float(years),
        "years_needed_for_0.10_difference": float(years * (smallest / 0.10) ** 2),
        "years_needed_for_0.20_difference": float(years * (smallest / 0.20) ** 2),
    }


def probabilistic_sharpe(excess: np.ndarray, threshold: float = 0.0) -> float:
    ratio = excess.mean() / excess.std(ddof=1)
    skew = stats.skew(excess)
    kurtosis = stats.kurtosis(excess, fisher=False)
    return psr_from_moments(ratio, len(excess), skew, kurtosis, threshold)


def psr_from_moments(
    ratio: float, size: int, skew: float, kurtosis: float, threshold: float
) -> float:
    spread = np.sqrt(1 - skew * ratio + (kurtosis - 1) / 4 * ratio**2)
    return float(stats.norm.cdf((ratio - threshold) * np.sqrt(size - 1) / spread))


def expected_best_sharpe(trials: int, variance: float) -> float:
    if trials < 2 or variance <= 0:
        return 0.0
    gamma = 0.5772156649015329
    return float(
        np.sqrt(variance)
        * (
            (1 - gamma) * stats.norm.ppf(1 - 1 / trials)
            + gamma * stats.norm.ppf(1 - 1 / (trials * np.e))
        )
    )


def deflated_sharpe(excess: np.ndarray, trial_sharpes: np.ndarray) -> dict[str, float]:
    trials = len(trial_sharpes)
    variance = float(np.var(trial_sharpes, ddof=1)) if trials > 1 else 0.0
    threshold = expected_best_sharpe(trials, variance)
    return {
        "trials": int(trials),
        "best_expected_by_luck": threshold,
        "probability_above_luck": probabilistic_sharpe(excess, threshold),
    }
