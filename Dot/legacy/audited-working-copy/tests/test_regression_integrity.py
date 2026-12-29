from dataclasses import replace
import json

import numpy as np
import pytest

from quantlab.engine.types import BacktestResult
from quantlab.stats.metrics import benchmark_regression, guarded_regression, newey_west, summarize


def path(returns):
    n = len(returns) + 1
    return BacktestResult(np.arange(n).astype("timedelta64[D]") + np.datetime64("2000-01-01"),
                          np.r_[1., np.cumprod(1 + returns)], np.ones(n),
                          np.ones((n, 1)), np.zeros(n), np.zeros(n))


def test_identical_760_observations():
    x = np.random.default_rng(50).normal(.0002, .005, 760)
    same = path(x)
    got = summarize(same, 252, same)
    assert got["alpha_t_stat"] is None and got["alpha_p_value"] is None
    assert got["alpha_inference_reason"] == "zero_or_numerically_unresolved_residual_variance"
    assert got["beta"] == pytest.approx(1)
    assert got["alpha_per_year"] == pytest.approx(0, abs=1e-12)
    json.dumps(got, allow_nan=False)


@pytest.mark.parametrize("affine_noise", [0., 1e-18])
def test_affine_and_unresolved_variance(affine_noise):
    x = np.linspace(-.04, .04, 760)
    y = .005 + 2*x + affine_noise*np.random.default_rng(2).normal(size=len(x))
    got = guarded_regression(y, np.c_[np.ones(len(x)), x], 35, 0)
    assert got["t_stat"] is None and got["p_value"] is None
    assert got["coefficients"] == pytest.approx([.005, 2.])
    assert got["reason"] == "zero_or_numerically_unresolved_residual_variance"


def test_rank_failure_and_date_alignment():
    x = np.ones(50)
    got = guarded_regression(np.arange(50.), np.c_[x, x], 8, 0)
    assert got["reason"] == "rank_deficient_design"
    assert got["coefficients"] is None and got["t_stat"] is None
    a = path(np.random.default_rng(42).normal(0, .01, 60))
    for dates in (a.dates + np.timedelta64(1, "D"), np.r_[a.dates[:2], a.dates[1:-1]]):
        b = replace(a, dates=dates)
        got = benchmark_regression(a, b, 252)
        assert got["alpha_inference_reason"] == "unaligned_or_nonunique_return_intervals"
        assert got["alpha_t_stat"] is None and got["alpha_p_value"] is None


def test_noisy_fit_preserves_hac_estimates():
    rng = np.random.default_rng(37)
    x = rng.normal(0, .01, 760)
    a, b = path(.002 + .8*x + rng.normal(0, .003, 760)), path(x)
    design = np.c_[np.ones(760), b.excess_returns]
    lags = int(np.ceil(1.3 * np.sqrt(760)))
    beta, error = newey_west(a.excess_returns, design, lags)
    got = benchmark_regression(a, b, 252)
    assert got["alpha_inference_reason"] is None
    assert got["beta"] == pytest.approx(beta[1], abs=1e-14)
    assert got["alpha_per_year"] == pytest.approx(beta[0]*252, abs=1e-14)
    assert got["alpha_t_stat"] == pytest.approx(beta[0]/error[0], abs=1e-12)
    assert 0 <= got["alpha_p_value"] <= 1
    json.dumps(got, allow_nan=False)
