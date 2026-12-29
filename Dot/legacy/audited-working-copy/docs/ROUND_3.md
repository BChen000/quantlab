# Round 3: one volume limit, and the last ideas that free data can test

The plan (P-0003) was frozen and all ten new experiments were registered on 25 December 2026 before any of them ran (commit `bcacd98`). Version 1.4's reports are unchanged. The fill rules are in [EXECUTION.md](EXECUTION.md).

## Result

**No idea has a proven edge.** Codex's main finding was right and is fixed. The corrected opening-range results are almost the same as before, and no verdict changes. Of the three new ideas, one shows a price pattern that is worth a note, not a trade.

## Opening range on Bitcoin, before and after

In version 1.4 a purchase and its stop could each take 10% of the same minute. Now all orders of the account share one 10%.

| Idea | Runs, 1.4 and 1.5 | Minutes above the limit | Return a year | Result in dollars | Main test, Sharpe gap | p |
|---|---|---:|---:|---:|---:|---:|
| DOT-Y3.1, 00:00 UTC | R-0033, R-0051 | 578, 0 | -40.5%, -40.2% | -663,620, -658,503 | -4.29, -4.25 | <0.001, <0.001 |
| DOT-Y3.1, New York open | R-0034, R-0052 | 300, 0 | -36.2%, -36.2% | -574,189, -572,918 | -4.31, -4.30 | <0.001, <0.001 |
| DOT-Y3.2, wait for a close | R-0035, R-0043 | 578, 0 | -40.5%, -40.2% | -663,620, -658,503 | -0.13, -0.08 | 0.40, 0.59 |
| DOT-Y3.3, busy days only | R-0036, R-0044 | 115, 0 | -21.1%, -21.1% | -302,300, -302,647 | +0.33, +0.28 | 0.08, 0.11 |
| DOT-Y3.4, three entries | R-0037, R-0045 | 1,115, 0 | -42.9%, -42.7% | -719,693, -714,874 | -0.28, -0.31 | 0.42, 0.41 |
| DOT-Y3.5, hold to stop or target | R-0038, R-0046 | 575, 0 | -40.2%, -40.2% | -657,309, -656,289 | -0.03, -0.05 | 0.65, 0.41 |

- **What the yearly return means.** The account is refilled to $100,000 for every session, so the return is an index of its daily returns. The dollars are the real total. The first rule lost $658,503 and needed all of that as new money.
- **Some losses got a little smaller.** Fewer dollars are traded, because a stop now cancels the rest of a purchase, and an order is cancelled if the price reaches the stop before anything was bought. That is not a better rule.
- **Stops take longer:** 97.5% of the UTC stops need more than one minute instead of 95.0%, on average 15.5 extra minutes. 10% of one minute's volume is often less than the position.
- **Clock times, now with all costs.** The same rule bought at the same times on other days loses as much per trade: UTC -0.667% against -0.651% (p = 0.81), New York -0.616% against -0.625% (p = 0.32). The breakout adds nothing that can be seen.
- **Before spread, impact and fees** the average trade still loses 0.10% (UTC) and 0.02% (New York).
- **DOT-Y3.4** compares two ways to spend one daily risk of 1%: all of it on the first breakout, or a third on each of three.
- **One piece of evidence.** R-0043, R-0046 and R-0051 make the same decision at least 99% of the time.

The table with participation, delayed stops, exposure, costs, both Sharpe ratios and verdicts is [below](#full-comparison).

## Repeated with the new code

- **Bitcoin density rule, R-0039:** every number of R-0030 comes back. It places one order at a time, so the shared limit changes nothing.
- **SPY opening low, R-0040:** every headline number of R-0031 comes back. The order at the open no longer looks at the volume of the same day. That limit never mattered for the main result; only the side rows for accounts of $10 million and more move a little. The first comparison row now shows the main test itself (p = 0.763, not 0.765).

## The three new ideas

### DOT-Y2.3: crossings of density levels against failed approaches (R-0047)

Does Bitcoin go further after it closes beyond an old density level than after it touches the level and falls back? Moves are measured over seven days, in the direction of the crossing.

| | Crossings | Failed approaches | Difference | p |
|---|---:|---:|---:|---:|
| Both directions | +0.90% (179) | -1.72% (176) | **+2.63%** (+0.68% to +4.57%) | 0.010 |
| From below | +0.58% (91) | -1.35% (83) | +1.92% (-0.68% to +4.53%) | 0.13 |
| From above | +1.23% (88) | -2.06% (93) | +3.30% (+0.41% to +6.18%) | 0.029 |

- **The pattern:** the price tends to turn back after a failed approach. The difference has the same sign in all three periods (+1.8%, +2.6%, +3.0%).
- **Not proven.** With 39 ideas, luck alone gives at least one p-value this small about one time in three. After the correction it is 0.40 (Benjamini-Hochberg and Holm) and 1 (Benjamini-Yekutieli).
- **Depends on the horizon:** nothing after one day (0.0%, p = 0.95), clear after three (+1.7%, p = 0.002), larger but less certain after 14 (+2.8%, p = 0.055) and 30 (+4.2%, p = 0.061). Seven days was fixed in advance.
- **Allowing for the move before the event and for volatility,** the difference is +3.4% (t = 2.8).
- **Not tradable as tested.** The registered account bought after crossings from below and held seven days. It lost 0.8% a year after costs and earned 1.7% without fees.
- **The strongest part was not traded:** after the price dipped below a level and closed above it again, it rose 2.1% in seven days, against 0.6% in an average week. On its own that is not clear either (p = 0.15). Building a rule on it now would be fitting to this result. It needs to be a new idea with its own fresh data.
- **What would count:** the same rule, unchanged, on data that does not exist yet. A forward test needs years. With 12.8 years of data the test can only detect about 2.6%.

### DOT-I2.2: residual momentum (R-0048, reference only)

Twelve US industries, 1954 to 2017. The industries cannot be bought, so this cannot show a tradable result.

| | Return a year | Sharpe | Worst fall |
|---|---:|---:|---:|
| Residual momentum, three components removed | 13.3% | 0.62 | -43% |
| Plain momentum | 13.9% | 0.64 | -43% |
| Momentum divided by its volatility | 13.9% | 0.66 | -45% |
| Residual reversal | 9.7% | 0.39 | -57% |
| All industries in equal parts | 11.7% | 0.54 | -50% |

- **Main test:** removing the components does not beat plain momentum. Sharpe gap -0.02 (-0.13 to +0.10), p = 0.77. This is a fairly sharp answer: 63 years would show a gap of 0.16.
- **One or five components** instead of three: 14.1% and 11.5% a year. The more is removed, the worse it gets.
- **The other direction,** buying the weakest residuals, is worse.

### DOT-I2.3: Hurst switch (R-0049 and R-0050)

| | SPY, 1999 to 2021 | Bitcoin, 2014 to 2026 |
|---|---:|---:|
| Hurst switch | 5.3% a year | 22.4% a year |
| Same switch with autocorrelation | 3.8% | -2.3% |
| Always follow the last month | 4.8% | 33.5% |
| Always bet against it | 3.4% | -2.3% |
| Buy and hold | 7.2% | 39.7% |
| **Main test, Sharpe gap to autocorrelation** | +0.13 (-0.24 to +0.49), p = 0.48 | +0.44 (-0.17 to +1.05), p = 0.16 |

- **Inconclusive in both markets.** The Hurst switch did better than the autocorrelation switch, but by no more than luck can do. The test can only see gaps of about 0.5 on SPY and 0.8 on Bitcoin.
- **It did not beat holding** in either market. On Bitcoin, always following the last month did better than switching.
- **Exposure** was 47% against 40% on SPY and 50% against 51% on Bitcoin.
- This is a daily version. The idea speaks of minutes, which are free only for Bitcoin.

## What was known before the runs

- **The older results.** R-0030 to R-0038 were known. No rule, setting or date changed because of them.
- **How the fill rules were chosen.** They were written in EXECUTION.md and tested on made-up prices before any new return was seen. Where the data leaves the order of events open, the unfavourable one is used.
- **Trade counts.** A speed check on the real minutes printed the number of trades of the six opening-range rules, not returns.
- **A rehearsal.** All ten experiments ran once in a throwaway copy to find crashes. Only times and the words "passed" or "failed" of the separate checkers were printed. For the industry test, differences between two calculations were printed too, not the values.
- **The horizon and settings of the new ideas** were written into the experiment files before any event was counted.

## Two runs of two experiments

R-0041 and R-0042 came first. Their comparison of clock times left out sessions whose first order failed and a later one traded: 69 of 3,889 trades in UTC and 21 of 2,273 in New York. R-0051 and R-0052 repeat them with that fixed. Every other number is identical, the p-value of that side test moves from 0.815 to 0.81 and from 0.285 to 0.315, and both sets are kept.

One check was made after the result of DOT-Y2.3 was known: moving the events to other dates, all together, for every possible shift. It gives p = 0.016, close to the main test's 0.010. It does not count as evidence.

## Not tested yet

- **25 of 39 ideas.** 24 need data that is not free. DOT-Y2.2 is covered by the variations inside DOT-Y2.1.
- Every idea that free data can test has now been tested at least once.
- SPY prices after March 2021 are still unused.

## Full comparison

Made by `python tools/compare_fill_rules.py` from the saved logs. "Shared limit" is 10% of the smaller of the minute's volume and the average of the 60 minutes before. For version 1.4, the wait of a stop counts from its first sale.

**DOT-Y3.1, 00:00 UTC**

| | R-0033, version 1.4 | R-0051, version 1.5 |
|---|---:|---:|
| Trades | 3,903 | 3,889 |
| Minutes above the shared limit | 578 | 0 |
| Largest share of a minute's volume | 20.0% | 10.0% |
| Stops that needed more than one minute | 95.0% | 97.5% |
| Average extra minutes to finish a stop | 15.10 | 15.52 |
| Average exposure | 3.81% | 3.75% |
| Fees, spread, impact, one way | 0.201% + 0.043% + 0.036% | 0.201% + 0.043% + 0.036% |
| Result of all trades in dollars | -663,620 | -658,503 |
| Return a year (index) | -40.49% | -40.25% |
| Sharpe, daily returns | -5.509 | -5.505 |
| Sharpe, monthly returns | -3.514 | -3.475 |
| Main test, Sharpe gap | -4.292 (-5.545 to -3.039) | -4.254 (-5.506 to -3.002) |
| Main test, p | <0.001 | <0.001 |
| Verdict | contradicted | contradicted |

**DOT-Y3.1, New York open**

| | R-0034, version 1.4 | R-0052, version 1.5 |
|---|---:|---:|
| Trades | 2,283 | 2,273 |
| Minutes above the shared limit | 300 | 0 |
| Largest share of a minute's volume | 20.0% | 10.0% |
| Stops that needed more than one minute | 95.8% | 98.1% |
| Average extra minutes to finish a stop | 11.94 | 12.30 |
| Average exposure | 2.40% | 2.39% |
| Fees, spread, impact, one way | 0.201% + 0.044% + 0.042% | 0.201% + 0.044% + 0.042% |
| Result of all trades in dollars | -574,189 | -572,918 |
| Return a year (index) | -36.22% | -36.16% |
| Sharpe, daily returns | -4.767 | -4.756 |
| Sharpe, monthly returns | -3.534 | -3.516 |
| Main test, Sharpe gap | -4.312 (-5.553 to -3.071) | -4.295 (-5.522 to -3.068) |
| Main test, p | <0.001 | <0.001 |
| Verdict | contradicted | contradicted |

**DOT-Y3.2, wait for a close**

| | R-0035, version 1.4 | R-0043, version 1.5 |
|---|---:|---:|
| Trades | 3,903 | 3,889 |
| Minutes above the shared limit | 578 | 0 |
| Largest share of a minute's volume | 20.0% | 10.0% |
| Stops that needed more than one minute | 95.0% | 97.5% |
| Average extra minutes to finish a stop | 15.10 | 15.52 |
| Average exposure | 3.81% | 3.75% |
| Fees, spread, impact, one way | 0.201% + 0.043% + 0.036% | 0.201% + 0.043% + 0.036% |
| Result of all trades in dollars | -663,620 | -658,503 |
| Return a year (index) | -40.49% | -40.25% |
| Sharpe, daily returns | -5.509 | -5.505 |
| Sharpe, monthly returns | -3.514 | -3.475 |
| Main test, Sharpe gap | -0.131 (-0.500 to +0.238) | -0.081 (-0.461 to +0.298) |
| Main test, p | 0.400 | 0.592 |
| Verdict | inconclusive | inconclusive |

**DOT-Y3.3, busy days only**

| | R-0036, version 1.4 | R-0044, version 1.5 |
|---|---:|---:|
| Trades | 1,189 | 1,185 |
| Minutes above the shared limit | 115 | 0 |
| Largest share of a minute's volume | 20.0% | 10.0% |
| Stops that needed more than one minute | 95.8% | 97.3% |
| Average extra minutes to finish a stop | 16.74 | 16.88 |
| Average exposure | 1.82% | 1.82% |
| Fees, spread, impact, one way | 0.203% + 0.043% + 0.039% | 0.203% + 0.043% + 0.039% |
| Result of all trades in dollars | -302,300 | -302,647 |
| Return a year (index) | -21.08% | -21.10% |
| Sharpe, daily returns | -3.561 | -3.564 |
| Sharpe, monthly returns | -3.187 | -3.196 |
| Main test, Sharpe gap | +0.327 (-0.057 to +0.710) | +0.279 (-0.080 to +0.638) |
| Main test, p | 0.084 | 0.110 |
| Verdict | inconclusive | inconclusive |

**DOT-Y3.4, three entries**

| | R-0037, version 1.4 | R-0045, version 1.5 |
|---|---:|---:|
| Trades | 6,719 | 6,631 |
| Minutes above the shared limit | 1,115 | 0 |
| Largest share of a minute's volume | 20.0% | 10.0% |
| Stops that needed more than one minute | 92.2% | 95.9% |
| Average extra minutes to finish a stop | 13.36 | 14.16 |
| Average exposure | 3.95% | 3.88% |
| Fees, spread, impact, one way | 0.201% + 0.043% + 0.028% | 0.201% + 0.043% + 0.028% |
| Result of all trades in dollars | -719,693 | -714,874 |
| Return a year (index) | -42.91% | -42.70% |
| Sharpe, daily returns | -7.723 | -7.769 |
| Sharpe, monthly returns | -3.797 | -3.781 |
| Main test, Sharpe gap | -0.283 (-1.093 to +0.527) | -0.305 (-1.149 to +0.538) |
| Main test, p | 0.425 | 0.414 |
| Verdict | inconclusive | inconclusive |

**DOT-Y3.5, hold to stop or target**

| | R-0038, version 1.4 | R-0046, version 1.5 |
|---|---:|---:|
| Trades | 3,878 | 3,864 |
| Minutes above the shared limit | 575 | 0 |
| Largest share of a minute's volume | 20.0% | 10.0% |
| Stops that needed more than one minute | 95.0% | 97.4% |
| Average extra minutes to finish a stop | 15.14 | 15.55 |
| Average exposure | 4.19% | 4.16% |
| Fees, spread, impact, one way | 0.201% + 0.043% + 0.035% | 0.201% + 0.043% + 0.035% |
| Result of all trades in dollars | -657,309 | -656,289 |
| Return a year (index) | -40.22% | -40.16% |
| Sharpe, daily returns | -5.321 | -5.337 |
| Sharpe, monthly returns | -3.542 | -3.523 |
| Main test, Sharpe gap | -0.028 (-0.154 to +0.097) | -0.048 (-0.169 to +0.074) |
| Main test, p | 0.649 | 0.408 |
| Verdict | inconclusive | inconclusive |
