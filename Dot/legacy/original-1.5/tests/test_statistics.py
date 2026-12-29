import numpy as np
import pytest
from scipy import stats as sps

from conftest import flat_schedule, random_market
from quantlab.engine import Execution, run_vector
from quantlab.engine.types import BacktestResult
from quantlab.stats.bootstrap import paired_bootstrap, politis_white_block, stationary_indices
from quantlab.stats.metrics import longest_underwater_days, newey_west, sharpe, sortino, summarize
from quantlab.stats.multiple import (
    benjamini_hochberg,
    best_sharpe_test,
    bonferroni,
    holm,
)
from quantlab.stats.sharpe_test import (
    expected_best_sharpe,
    power_analysis,
    psr_from_moments,
    sharpe_difference_and_gradient,
    sharpe_difference_test,
)
from quantlab.stats.timing import circular_shift_test, no_trend_simulation
from quantlab.stats.walkforward import walk_forward
from quantlab.strategies import get_strategy


def curve(values, first="2020-01-01", step=1):
    count = len(values)
    start = np.datetime64(first)
    return BacktestResult(
        dates=start + np.arange(count) * step,
        equity=np.array(values, dtype=float),
        cash_growth=np.ones(count),
        weights=np.ones((count, 1)),
        traded=np.zeros(count),
        costs=np.zeros(count),
    )


def ar1(rng, size, rho):
    noise = rng.normal(size=size)
    out = np.empty(size)
    out[0] = noise[0] / np.sqrt(1 - rho**2)
    for t in range(1, size):
        out[t] = rho * out[t - 1] + noise[t]
    return out


def test_metrics_by_hand():
    run = curve([100, 120, 90, 99], step=365)
    out = summarize(run, 1)
    returns = np.array([0.2, -0.25, 0.1])
    assert out["max_drawdown"] == pytest.approx(-0.25)
    assert out["max_drawdown_date"] == str(run.dates[2])
    assert out["cagr"] == pytest.approx(0.99 ** (365.25 / 1095) - 1)
    assert out["sharpe"] == pytest.approx(returns.mean() / returns.std(ddof=1))
    assert out["sortino"] == pytest.approx(returns.mean() / np.sqrt(0.25**2 / 3))
    assert longest_underwater_days(run.dates, run.equity) == 730


def test_sharpe_is_measured_over_cash():
    assert sharpe(np.array([0.01, 0.03, 0.02]), 12) == pytest.approx(0.02 / 0.01 * np.sqrt(12))
    assert sharpe(np.zeros(5), 12) == 0 and sortino(np.ones(5), 12) == 0


def test_newey_west_matches_white_errors_without_lags():
    rng = np.random.default_rng(0)
    x = np.column_stack((np.ones(400), rng.normal(size=400)))
    y = x @ [0.5, 2.0] + rng.normal(size=400) * (1 + np.abs(x[:, 1]))
    beta, error = newey_west(y, x, 0)
    inverse = np.linalg.inv(x.T @ x)
    residual = y - x @ beta
    white = inverse @ (x.T * residual**2) @ x @ inverse * 400 / 398
    assert np.allclose(error, np.sqrt(np.diag(white)))


def test_deflated_sharpe_matches_the_published_example():
    daily = 2.5 / np.sqrt(250)
    threshold = expected_best_sharpe(100, 0.5 / 250)
    assert threshold == pytest.approx(0.1132, abs=1e-4)
    assert psr_from_moments(daily, 1250, -3, 10, threshold) == pytest.approx(0.9004, abs=1e-3)


def test_expected_best_sharpe_matches_simulation():
    rng = np.random.default_rng(1)
    best = rng.normal(0, 0.3, size=(20_000, 50)).max(axis=1).mean()
    assert expected_best_sharpe(50, 0.09) == pytest.approx(best, rel=0.02)


def test_sharpe_gradient_matches_finite_differences():
    point = np.array([0.006, 0.004, 0.0021, 0.0016])
    _, gradient = sharpe_difference_and_gradient(point)
    step = 1e-7
    numeric = [
        (sharpe_difference_and_gradient(point + step * e)[0] - sharpe_difference_and_gradient(point - step * e)[0]) / (2 * step)
        for e in np.eye(4)
    ]
    assert np.allclose(gradient, numeric, rtol=1e-4)


def test_sharpe_test_error_matches_theory_for_independent_normals():
    rng = np.random.default_rng(2)
    a, b = rng.normal(0.01, 0.04, (2, 6000))
    out = sharpe_difference_test(a, b, 1, 1, 400, 0)
    sa, sb = a.mean() / a.std(), b.mean() / b.std()
    theory = np.sqrt((2 + (sa**2 + sb**2) / 2) / 6000)
    assert out["standard_error"] == pytest.approx(theory, rel=0.06)
    assert out["low"] < out["difference"] < out["high"]


def test_sharpe_test_finds_a_planted_difference_and_ignores_identical_series():
    rng = np.random.default_rng(3)
    base = rng.normal(0.005, 0.04, 900)
    better = base + 0.006 + rng.normal(0, 0.01, 900)
    assert sharpe_difference_test(better, base, 12, 3, 999, 0)["p_value"] < 0.01
    assert sharpe_difference_test(base, base, 12, 3, 99, 0)["p_value"] == 1.0


def test_power_formula_round_trip():
    out = power_analysis(0.1, 25, 0.1)
    reach = sps.norm.isf(0.025) + sps.norm.ppf(0.8)
    assert out["smallest_detectable_difference"] == pytest.approx(0.1 * reach)
    assert out["years_needed_for_observed_difference"] == pytest.approx(25 * reach**2)


def test_stationary_blocks_have_the_requested_length():
    rng = np.random.default_rng(4)
    index = np.concatenate(list(stationary_indices(500, 400, 8, rng)))
    joined = (np.diff(index, axis=1) % 500 == 1).mean()
    assert joined == pytest.approx(1 - 1 / 8 + 1 / 8 / 500, abs=0.005)
    assert index.min() == 0 and index.max() == 499


ARCH_9_BLOCKS = {0.0: 2.6768, 0.5: 15.6467, 0.8: 27.4688}


def test_block_length_grows_with_dependence_and_matches_arch():
    rng = np.random.default_rng(5)
    lengths = []
    for rho in (0.0, 0.5, 0.8):
        series = ar1(rng, 1500, rho)
        mine = politis_white_block(series)
        assert mine == pytest.approx(ARCH_9_BLOCKS[rho], rel=0.1)
        lengths.append(mine)
    assert lengths == sorted(lengths)


def test_block_bootstrap_sees_dependence_that_a_plain_one_misses():
    rng = np.random.default_rng(6)
    series = 0.005 + 0.03 * ar1(rng, 2000, 0.6)
    flat = np.zeros(2000)
    width = {}
    for block in (1, 40):
        out = paired_bootstrap(series, flat + rng.normal(0, 1e-3, 2000), flat, 12, 1500, block, 0)
        entry = out["estimates"]["strategy_cagr"]
        width[block] = entry["high"] - entry["low"]
    assert width[40] / width[1] == pytest.approx(2.0, abs=0.35)


def test_p_value_corrections_by_hand():
    p = np.array([0.01, 0.04, 0.03, 0.005])
    assert np.allclose(bonferroni(p), [0.04, 0.16, 0.12, 0.02])
    assert np.allclose(holm(p), [0.03, 0.06, 0.06, 0.02])
    assert np.allclose(benjamini_hochberg(p), [0.02, 0.04, 0.04, 0.02])
    harmonic = 1 + 1 / 2 + 1 / 3 + 1 / 4
    assert np.allclose(benjamini_hochberg(p, True), np.minimum(np.array([0.02, 0.04, 0.04, 0.02]) * harmonic, 1))


def test_grid_test_with_one_variant_equals_the_one_sided_pair_test():
    rng = np.random.default_rng(7)
    base = rng.normal(0.005, 0.04, 600)
    other = 0.7 * base + rng.normal(0.0035, 0.025, 600)
    pair = sharpe_difference_test(other, base, 12, 5, 8000, 0)
    grid = best_sharpe_test(other[:, None], base, 8000, 5, 1)
    assert pair["difference"] > 0
    assert grid["best_t_stat"] == pytest.approx(pair["t_stat"], rel=1e-9)
    assert grid["p_value"] == pytest.approx(pair["p_value"] / 2, abs=0.025)


def test_adding_poor_variants_makes_a_winner_less_convincing():
    rng = np.random.default_rng(14)
    base = rng.normal(0.005, 0.04, 600)
    good = (base + rng.normal(0.0025, 0.02, 600))[:, None]
    crowd = np.column_stack((good, base[:, None] + rng.normal(0, 0.02, (600, 25))))
    alone = best_sharpe_test(good, base, 2000, 3, 0)["p_value"]
    assert best_sharpe_test(crowd, base, 2000, 3, 0)["p_value"] > alone


def test_shift_test_rewards_a_real_trend_and_not_a_constant_position():
    rng = np.random.default_rng(8)
    regime = np.repeat(rng.choice((-0.05, 0.055), size=40), 9)
    trending = regime + rng.normal(0, 0.02, len(regime))
    cash = np.full(len(regime), 0.001)
    assert circular_shift_test(flat_schedule(trending, cash, 3), 12)["p_value"] < 0.01
    always_up = np.abs(rng.normal(0.01, 0.005, 240)) + 0.002
    assert circular_shift_test(flat_schedule(always_up, np.zeros(240), 6), 12)["p_value"] == 1.0


def test_no_trend_simulation_detects_planted_trends():
    rng = np.random.default_rng(9)
    regime = np.repeat(rng.choice((-0.04, 0.045), size=60), 12)
    trending = regime + rng.normal(0, 0.03, len(regime))
    plan = flat_schedule(trending, np.zeros(len(regime)), 6)
    for method in ("shuffle", "random_sign"):
        assert no_trend_simulation(plan, 12, 499, 0, method)["p_value"] < 0.01


def test_walk_forward_choices_ignore_the_future():
    data = random_market(12)
    decide = get_strategy("ma_timing").decide
    grid = [{"lookback_months": n} for n in (3, 6, 12)]
    start = int(np.flatnonzero(~np.isnan(decide(data, grid[-1])[:, 0]))[0])
    _, full, _ = walk_forward(data, decide, grid, Execution(), start, 36, 12)
    _, short, _ = walk_forward(data.head(data.rows - 400), decide, grid, Execution(), start, 36, 12)
    assert short == full[: len(short)] and len(short) < len(full)


@pytest.mark.slow
def test_false_alarm_rates_are_near_five_percent():
    rng = np.random.default_rng(10)
    alarms = {"sharpe": 0, "shift": 0}
    sims = 300
    for k in range(sims):
        common = rng.standard_t(6, 300) * 0.03
        a = 0.005 + common
        b = 0.005 + 0.7 * common + np.sqrt(1 - 0.49) * rng.standard_t(6, 300) * 0.03
        alarms["sharpe"] += sharpe_difference_test(a, b, 12, 3, 199, k)["p_value"] <= 0.05
        plan = flat_schedule(np.maximum(a, -0.9), np.zeros(300), 12)
        alarms["shift"] += circular_shift_test(plan, 12)["p_value"] <= 0.05
    assert 0.02 <= alarms["sharpe"] / sims <= 0.09
    assert alarms["shift"] / sims <= 0.09


def test_summary_ratios_subtract_cash():
    run = curve([100, 102, 101, 104], step=30)
    paid = BacktestResult(run.dates, run.equity, np.array([1, 1.005, 1.005, 1.005]), run.weights, run.traded, run.costs)
    excess = run.returns - 0.005
    assert summarize(paid, 12)["sharpe"] == pytest.approx(sharpe(excess, 12))
    assert summarize(paid, 12)["sortino"] == pytest.approx(sortino(excess, 12))
    assert summarize(paid, 12)["sharpe"] < summarize(run, 12)["sharpe"]


def test_best_sharpe_test_finds_a_real_winner_and_ignores_leverage():
    rng = np.random.default_rng(13)
    benchmark = rng.normal(0.005, 0.04, 900)
    scaled = np.column_stack([benchmark * k for k in (0.5, 1.5, 3.0)] + [benchmark - 0.002])
    assert best_sharpe_test(scaled, benchmark, 999, 4, 0)["p_value"] > 0.9
    winner = np.column_stack((scaled, benchmark + 0.005 + rng.normal(0, 0.01, 900)))
    assert best_sharpe_test(winner, benchmark, 999, 4, 0)["p_value"] < 0.01
