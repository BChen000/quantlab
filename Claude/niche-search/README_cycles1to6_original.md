# Independent niche-stock alpha search, cycles 1 to 6
Claude, 2026-12-28. Independent of Dot. Data through 2022 only.

**Final decision: no edge found, no paper trial. 0 of 8 wide tests passed, and the cycle 5 insider lead failed when retested with better data. The search stops here, as planned.**

## Cycle 6: eight wide tests with better prices
Prices as actually traded for 7,606 company tickers, 2011-2022, from DoltHub. From 2019 they include companies that later disappeared. Every company was linked to its ticker as of the date. Each trade is compared with 20 similar stocks over 63 trading days.

| Idea | Trades | Gap, 2011-2022 | p / adjusted for 30 tests | Gap, clean 2019-2022 | Same, after 1% cost | Typical trade, 2019-2022 |
|---|---|---|---|---|---|---|
| Insider cluster buys | 2,169 | +2.1% | 0.007 / 0.20 | +1.4% | +0.4% | -1.6% |
| Double earnings surprise | 2,419 | +1.8% | 0.025 / 0.62 | +1.4% | +0.4% | -0.8% |
| Backlog growth | 937 | -0.7% | 0.705 / 1.00 | -0.1% | -1.1% | -1.0% |
| Spin-offs | 67 | +2.1% | 0.237 / 1.00 | too few | too few | too few |
| Early filers | 4,880 | +1.1% | 0.057 / 1.00 | +1.2% | +0.2% | -2.9% |
| Unchanged reports | 10,906 | +0.3% | 0.213 / 1.00 | +0.6% | -0.4% | -0.6% |
| Shrinking share count | 3,394 | +1.1% | 0.081 / 1.00 | +1.0% | +0.0% | -1.4% |
| New large stakes 13D | 1,630 | +0.1% | 0.398 / 1.00 | +1.6% | +0.5% | -2.5% |

To pass, an idea needed adjusted p under 0.05 and a gain after costs in the clean sample with p under 0.10. None met either condition.

- Insider cluster buys: +2.4% in 2011-2018, where most failed companies are missing, but +1.4% in the clean years and +0.4% after costs (p = 0.37). Waiting five days turned the clean-sample gain negative. The locked 2023-2026 test in protocol/CANDIDATE_I1_ONE_SHOT.md is withdrawn; there is no reason to spend the holdout on it.
- Double earnings surprise looks better per trade (+4.0% in 2019-2022) than in the main test. Checked after the fact: energy, mining, metals and shipping made +14.5% in those years and -5.2% in 2011-2018. Everything else made +2.5%, or +0.1% without its best 1% of trades. That is a commodity boom and a few huge winners, not a rule to trade.
- The scorer was tested on 9,000 random fake events first and showed no bias (+0.4%, p = 0.21).

## Cycle 5: insider buying (superseded by cycle 6, where it failed)
Rule: three or more officers or directors each buy $10,000+ of their own company's stock on the open market within 30 days. Buy at the next open, hold 63 trading days. Stocks at $2+ trading $0.2M to $20M a day. Source: SEC Insider Transactions Data Sets, 2006-2022.

| Check | Gap vs 20 matched stocks over 63 days |
|---|---|
| As frozen, 2,149 trades | +2.6%, t = 4.3 |
| After removing 98 trades that were really under $2 | +2.5%, t = 4.1, 2,051 trades |
| 2006-2014 / 2015-2022 | +2.4% (t = 3.2) / +2.5% (t = 2.6) |
| Placebo: random look-alike stocks, 2,000 draws | none beat it, p = 0.0005 |
| Adjusted for all 22 tests | p = 0.011; with Dot's 50 added, p = 0.036 |
| After 1% round-trip cost | +1.5%, t = 2.4 |
| After 2% round-trip cost | about +0.5%, not significant |
| Buying 5 days later | +1.1%, t = 1.6 |
| 2020-2022 with 182 delisted-company trades added | +2.6% by month (t = 1.6); +1.1% per trade, +0.1% after costs |

As a portfolio at 0.5% per side it made 15.9% a year against 8.2% for the small-stock basket, with a worst drop of 49%. Both numbers are flattered by missing delisted companies. It trailed the basket in 4 of the last 5 years (2018, 2019, 2020, 2022).

It meets the frozen promotion rule, so it is a lead. It is not proof:
- Only about 45% of the companies with these events are still listed. Before 2020 the rest are missing from the test.
- A typical trade is close to flat; a few big winners make the average. Median and share figures are in FAILURES.md.
- Insider cluster buying is a well-known idea, so any edge may already be shrinking.
- Real costs in stocks trading $0.2M to $1M a day are often above 1% round trip, and that group had the largest gap.

I2, a chief executive or chief financial officer buying $100,000+: +2.5% (p = 0.007), adjusted p = 0.13, and only +1.1% after 2014. Failed.

protocol/CANDIDATE_I1_ONE_SHOT.md holds a locked, unrun test for 2023-2026. It needs the owner's explicit yes.

# Cycles 1 to 4: 0 of 12 return tests worked

## The 20 companies
| Company | What it depends on | Dataset tried |
|---|---|---|
| RICK | Texas nightclub alcohol | Texas Comptroller mixed beverage receipts, by permit |
| CORT, ACAD, SUPN, VNDA, PCRX | one or two drugs each | FDA adverse drug event reports by brand |
| IRMD, STAA, LMAT, TNDM, GKOS | one device line each | FDA device event reports by maker |
| PLOW, CMP | snow (plows, road salt) | NWS daily snowfall, 10 cities |
| CSV | funerals | CDC weekly deaths |
| PBT, SJT, SBR | oil and gas royalties | EIA oil and gas prices, two-month payout lag |
| IIIN, UFI, CULP | protected US products | Federal Register trade-case notices |
| TNDM again | rival's trouble | FDA reports on Medtronic MiniMed pumps |

None is on Dot's list. Cycle 3 borrowed SCI and MATW, and cycle 4 borrowed 32 other device makers, only as check samples.

## Results
Correlation is Spearman between the signal and the outcome. p is one-sided except family B. "Strict p" shuffles shared signals together or compares companies inside the same quarter. "Adjusted" is Holm across the 20 primary tests of cycles 1 to 4 on the strict p.

| Family | Does it see the business? corr / strict p / adjusted | Does it predict returns? corr / p | Trades net of 1% round trip vs basket |
|---|---|---|---|
| A Drug reports | 0.09 / 0.13 / 1.00 | -0.05 / 0.74 | -2.5% per trade, 87 trades |
| B Device reports | 0.13 / 0.11 / 1.00 | 0.04 / 0.61 | -1.0% (rising), -1.4% (falling) |
| C Texas alcohol, RICK | 0.28 / 0.026 / 0.46 | -0.02 / 0.56 | +2.4%, but always holding made +3.7% |
| D Snowfall | 0.45 / 0.006 / 0.12 | 0.03 / 0.43 | -0.6%, 33 trades |
| E Deaths, CSV | **0.49 / 0.0006 / 0.011** | 0.00 / 0.48 | +1.9%, t = 0.6; one trade is over 100% of it |
| F Royalty trusts | not tested | -0.02 / 0.74 | -0.5%, 374 trades |
| G Trade cases | not tested | 18 events, +2.1% gross vs +1.5% on random dates, p = 0.41 | +1.1%, t = 0.3 |
| H MiniMed trouble, TNDM | -0.05 / 0.62 / 1.00 | 0.03 / 0.43 | -5.1%, 16 trades |
| J Earnings-day reaction (C, D, E) | uses C, D, E | 0.04 / 0.30 | -1.1%, 78 trades |
| L Two-month early read (D, E) | uses D, E | 0.05 / 0.29 | -1.8%, 69 trades |
| K Deaths at SCI and MATW | 0.17 / 0.058 / 0.99 | -0.01 / 0.58 | -0.1%, 74 trades |
| B2 Device reports, 30 new makers | 0.13 / 0.12 / 1.00 | -0.02 / 0.77 | -1.5%, 58 quarters |

The deaths result still passes with Dot's 50 comparisons added to the count (adjusted p = 0.039).

## What it means
Public physical data can track these companies' sales. The stock did not react to it in any way I could trade: not over 30 days, not on earnings day, not with an earlier read. The simplest explanation is that investors already see the weather and the death counts. In-quarter correlations (0.16 snow, 0.15 deaths, p about 0.10 each) point that way but do not prove it.

## Power
One-company tests here could only detect correlations of about 0.2 to 0.4. Cycle 4 could detect about 0.085 and found -0.02. A small edge at single companies cannot be ruled out. For FDA device reports, a useful one is unlikely.

## Files
protocol/ frozen plans and hashes; code/ scoring, checks; data/ signals and first-filed revenue; results/ every trade window and every test; FAILURES.md; HOLDOUT_EXPOSURE.md; sources.csv.
Prices are not included. The scripts expect them at the path in code/engine.py.
