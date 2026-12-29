# Round 1: Dot's first 38 ideas

The plan was frozen and all six tests were registered on 25 December 2026, before any of them ran (commit `5bd1fcf`). The history also holds the older H-0001, so 39 ideas count in the corrections.

## Result

**No idea beat buy and hold by more than luck explains.** After correcting for 39 ideas, every p-value is 1.

| Idea | Test | Return a year | Buy and hold | Sharpe gap | p | Reading |
|---|---|---:|---:|---:|---:|---|
| DOT-I3.1 12-month price average | SPY 1998-12 to 2021-03, R-0017 | 8.33% | 7.33% | +0.26 (-0.24 to +0.75) | 0.26 | Unproven. Nearly the same test as H-0001 |
| DOT-Y2.1 density-peak breakouts | Bitcoin 2014-01 to 2026-11, R-0020 | 51.5% | 40.3% | +0.13 (-0.20 to +0.45) | 0.34 | Now reference only: its orders were too large to fill. Corrected in [ROUND_2.md](ROUND_2.md) |
| DOT-I2.1 learned one-month momentum | SPY 2003-02 to 2021-03, R-0015 | 6.42% | 11.03% | -0.15 (-0.69 to +0.39) | 0.50 | Worse than holding |
| DOT-I2.1, long history | US market 1931-07 to 2026-10, R-0016, reference | 8.81% | 10.78% | -0.01 (-0.18 to +0.16) | 0.91 | The same rule as fixed momentum: all 1,144 decisions are equal |
| DOT-X3.3 five-day opening low | SPY 1998-01 to 2021-03, R-0019 | 2.56% | 8.27% | -0.36 (-0.93 to +0.22) | 0.18 | A timing proxy. Weak even at the idea's own price. Round 2 adds a matched control |
| DOT-X3.1 overnight after three falls | SPY 1998-01 to 2021-03, R-0018, reference | 3.35% | 8.21% | -0.12 (-0.94 to +0.69) | 0.73 | Not clearly better than holding every night (p = 0.62) |

The Sharpe gap is the strategy minus buy and hold on monthly returns, with a 95% interval. "Unproven" is not "false": with this much data only large gaps can be detected.

## What to take from it

- **The 12-month average** had a much smaller worst fall than buy and hold, 22% against 55%. It returned less than buy and hold from 2010 on, 8.0% against 14.2% a year.
- **The Bitcoin rule** earned its lead in 2018 to 2022, the years in the video's own sample. From 2023 to November 2026 it made 24.5% a year against 38.7% for holding. Its worst fall was 82%, about the same as Bitcoin's 83%.
- **The two SPY dip ideas** do not justify paying for minute data. They were given easy conditions in the extra rows and still did not stand out.

## Not tested yet

- **Free data, rule not coded:** DOT-Y2.3, DOT-I2.2, DOT-I2.3. DOT-Y3.1 to Y3.5 were tested in round 2. DOT-Y2.2 is mostly covered inside DOT-Y2.1.
- **Needs data that is not free:** the other 24 ideas. The reasons are in `experiments/test_plan_round_1.json`.

## How it was checked

- Both backtest engines agree on every run.
- `tools/independent_check_rules.py` recalculates returns, Sharpe ratios, worst falls and Sharpe gaps from the raw files without using `quantlab` or any package. All of them match.
- Eleven bugs were planted in the new code. The tests catch all eleven, four of them only after the tests were improved.
- Prices of SPY after March 2021 were not used, so they are still available as a fresh check.
