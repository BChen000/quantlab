# Round 2: corrected fills and the opening-range ideas

The plan (P-0002) was frozen and all nine experiments were registered on 25 December 2026 before any of them ran (commit `46e9602`). Version 1.3's reports are unchanged. Orders now follow [EXECUTION.md](EXECUTION.md).

## Corrections after Codex's fourth audit

The numbers below are the ones of version 1.4 and stay as they were. Read them with these corrections. New results: [ROUND_3.md](ROUND_3.md).

- **The opening-range runs R-0033 to R-0038 are no longer counted as tradable.** A purchase and its stop could each take 10% of the same minute's volume. The corrected runs differ little, and no verdict changes.
- **The comparison of clock times is only a diagnostic.** It leaves out costs and sizes, and its exit times come from what happened after the entry. Version 1.5 has a comparison with all costs.
- **Leaving out the best trades shows concentration only.** All other fills stay as they were, though an account of another size would have traded differently.
- **Workable sizes** are the largest of the sizes tried, under the assumed spread, impact and fees. They are not measured capacities.
- **DOT-Y3.4** compares two ways to spend one daily risk of 1%, not one trade against more trades.
- **The yearly returns of the opening-range rules** are an index of daily returns. In dollars, the first rule lost $663,620.

## Result

**No idea has a proven edge.** After correcting for all 39 ideas, every p-value is 1. The opening-range rules lose heavily on Bitcoin, even with no fees.

### The Bitcoin density rule, corrected (E-0009, R-0030)

| | Old model, R-0020 | With limits and impact, R-0030 | Buy and hold, same limits |
|---|---:|---:|---:|
| Return a year | 51.5% | 49.0% | 40.2% |
| Sharpe ratio, daily | 0.97 | 0.94 | 0.81 |
| Worst fall | -82% | -82% | -83% |

- **Main test:** Sharpe gap +0.10 (-0.20 to +0.41), p = 0.46. Unproven. This is the second attempt at the idea, so its p-value counts as 0.91 before the correction for the other ideas.
- **Costs:** about 1.0% of each trade instead of 0.45%: fees 0.23%, spread 0.05%, impact 0.45%, price drift while waiting 0.28%. Only 46% of the 156 changes of position finish the same day.
- **Capacity:** about $100,000 kept constant. At $1 million it gives up 3.6 points a year. Starting with $10 million and compounding, it earns 39.1% against 38.6% for holding, so the lead is gone.
- **A few trades carry it.** It made 62 trades and 26% made money. Without the best one it earns 30.3% a year, without the best five -1.2%, without the best ten -15.6%. Without the worst one, five and ten: 60.9%, 68.9% and 74.7%.
- **When it helped:** below the long-run average price it gained 2.9 log points a year while holding lost 3.5. Above it, both gained 37. In 2023 to 2026 it earned 21.6% a year against 38.7%.
- **Random levels:** it beats 199 versions with the same levels moved elsewhere at p = 0.05, right at the line and before any correction. A plain 20-day channel does as well (Sharpe gap +0.04, p = 0.80).

### The SPY opening low against its control (E-0010 and E-0011)

| Version | Opening low | Any falling session | Sharpe gap | p |
|---|---:|---:|---:|---:|
| Next open to the open after, R-0031 | 2.28% | 3.05% | -0.05 (-0.42 to +0.31) | 0.76 |
| Signal close to next close, R-0032, reference | 3.65% | 3.82% | +0.01 (-0.34 to +0.36) | 0.95 |

The five-day low adds nothing visible to "the day fell", with either timing. That is no reason to pay for minute prices.

### Opening range on Bitcoin, 2014 to November 2026

The account is refilled to $100,000 for every session. Returns a year are the daily returns chained together.

| Idea | Main comparison | Return a year | Compared with | Sharpe gap | p | Without fees |
|---|---|---:|---:|---:|---:|---:|
| DOT-Y3.1, 00:00 UTC, R-0033 | Buy and hold | -40.5% | 40.2% | -4.29 (-5.55 to -3.04) | <0.001 | -19.2% |
| DOT-Y3.1, New York open, R-0034 | Buy and hold | -36.2% | 40.2% | -4.31 (-5.55 to -3.07) | <0.001 | -12.3% |
| DOT-Y3.2, wait for a close, R-0035 | Buy stop | -40.5% | -39.8% | -0.13 (-0.50 to +0.24) | 0.40 | -19.2% |
| DOT-Y3.3, busy days only, R-0036 | All days | -21.1% | -40.5% | +0.33 (-0.06 to +0.71) | 0.08 | -10.2% |
| DOT-Y3.4, three entries, R-0037 | First only | -42.9% | -40.5% | -0.28 (-1.09 to +0.53) | 0.43 | -15.7% |
| DOT-Y3.5, hold to stop or target, R-0038 | Out by the end | -40.2% | -40.5% | -0.03 (-0.15 to +0.10) | 0.65 | -19.1% |

- **The breakouts have no pull.** Before costs, the average UTC trade moved -0.044%. The same clock times on other days moved -0.004%, so the breakouts did not beat them (p = 0.98). From the New York open it was +0.024% against +0.004% (p = 0.20).
- **Costs are about 0.56% for a round trip.** That is more than ten times those moves.
- **Busy days lose less only because there are fewer trades.** Each trade loses more: 0.25% of the account against 0.17%. The two other filters of the idea: trend -24.3% a year, narrow range -17.3%.
- **Best trades:** removing the best 1, 5 or 10 of about 3,900 changes little. The losses are spread over thousands of trades.
- **No capacity is given,** because the rules earn less than cash at the smallest size.

This says little about shares or futures. Bitcoin never closes, so its "opening" is only a time on the clock, and Bitstamp's fees are high.

## What was known before the runs

- **The older results.** R-0019 and R-0020 were known when their corrected versions were registered. No rule or setting changed because of them.
- **Trade counts.** While comparing the two session engines on real data, the number of trades was printed. It showed that a compounding opening-range account could shrink until it could no longer trade. That is why these tests refill the account. No return was printed.
- **Four numbers of E-0011.** A rehearsal in a throwaway copy printed the return, Sharpe ratio, worst fall and Sharpe gap of its control. Its file was not changed. It is a reference run and never counts as evidence.

## Two runs of each experiment

R-0021 to R-0029 came first. They had two errors in side tables: leaving out trades with a refilled account, and the sentence on workable size. R-0030 to R-0038 repeat them with those tables fixed. Every main result is identical, and both sets are kept.

## Not tested yet

- **Free data, rule not coded:** DOT-Y2.3, DOT-I2.2, DOT-I2.3. Done since, in [ROUND_3.md](ROUND_3.md).
- **Needs data that is not free:** 24 ideas, listed in `experiments/test_plan_round_2.json`.
- SPY prices after March 2021 were not used.
