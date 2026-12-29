from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from quantlab.canon import pretty_json
from quantlab.stats.multiple import best_sharpe_test
from quantlab.stats.sharpe_test import sharpe_difference_test
from quantlab.stats.timing import MonthlySchedule, circular_shift_test, no_trend_simulation

MEAN = 0.0055
SPREAD = 0.045
LOOKBACK = 12
RATE = 0.0005


def stormy_noise(rng: np.random.Generator, size: int, count: int = 1) -> np.ndarray:
    alpha, beta, nu = 0.12, 0.83, 7
    shocks = rng.standard_t(nu, (size + 200, count)) / np.sqrt(nu / (nu - 2))
    variance = np.ones(count)
    out = np.empty_like(shocks)
    for t in range(len(shocks)):
        out[t] = np.sqrt(variance) * shocks[t]
        variance = (1 - alpha - beta) + alpha * out[t] ** 2 + beta * variance
    return out[200:]


def one(job: tuple[int, int, int]) -> dict[str, float]:
    seed, size, reps = job
    rng = np.random.default_rng([size, seed])
    noise = stormy_noise(rng, size, 2)
    first = MEAN + SPREAD * noise[:, 0]
    second = 0.7 * (MEAN + SPREAD * (0.8 * noise[:, 0] + 0.6 * noise[:, 1]))
    crowd = MEAN + SPREAD * (0.75 * noise[:, :1] + np.sqrt(1 - 0.75**2) * stormy_noise(rng, size, 8))
    edge = first + 0.2 / np.sqrt(12) * first.std()
    excess = MEAN + SPREAD * stormy_noise(rng, size + LOOKBACK)[:, 0]
    excess = np.maximum(excess, -0.9)
    ones = np.ones(len(excess))
    plan = MonthlySchedule(
        before=ones,
        after=1 + excess,
        cash_before=ones,
        cash_after=ones,
        signal_ratio=ones,
        lookback=LOOKBACK,
        first_scored=LOOKBACK - 1,
        rate=RATE,
        trades_at_close=False,
    )
    pair = sharpe_difference_test(first, second, 12, 6, reps, seed)
    out = {
        "sharpe_difference": pair["p_value"],
        "sharpe_difference_greater": pair["p_value_greater"],
        "sharpe_difference_less": pair["p_value_less"],
        "sharpe_difference_power_0.2": sharpe_difference_test(edge, second, 12, 6, reps, seed)["p_value"],
        "best_of_8_equal_variants": best_sharpe_test(crowd, first, reps, 8, seed)["p_value"],
        "signal_shift": circular_shift_test(plan, 12)["p_value"],
    }
    for method in ("shuffle", "random_sign"):
        out[f"no_trend_{method}"] = no_trend_simulation(plan, 12, reps, seed, method)["p_value"]
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sims", type=int, default=1000)
    parser.add_argument("--reps", type=int, default=399)
    parser.add_argument("--out", type=Path, default=Path("docs/calibration.json"))
    args = parser.parse_args()
    report = {"simulations": args.sims, "bootstrap_reps": args.reps, "nominal_level": 0.05, "months": {}}
    with ProcessPoolExecutor() as pool:
        for size in (267, 1191):
            jobs = [(k, size, args.reps) for k in range(args.sims)]
            found = list(pool.map(one, jobs, chunksize=10))
            rates = {name: float(np.mean([f[name] <= 0.05 for f in found])) for name in found[0]}
            report["months"][str(size)] = rates
            print(size, rates)
    args.out.write_text(pretty_json(report), encoding="utf-8")


if __name__ == "__main__":
    main()
