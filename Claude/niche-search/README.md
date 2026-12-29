# Independent niche-stock alpha search, cycles 1 to 20

## Cycle 20: true earnings-release dates (tests 71 to 74). None passed
Dates of 150,600 earnings releases, 2011 to 2022, from SEC search. Check: stocks move about twice their usual amount on those days, and all 16 Cal-Maine dates match Dot's list.

| Test | A year after costs | p |
|---|---|---|
| 71 Similar companies reported first (Dot's idea, every small stock) | -2.1% | 0.87 |
| 72 Own release-day reaction keeps going | +0.1% | 0.44 |
| 73 Bigger neighbours moved | -0.5% | 0.66 |
| 74 Gross profit and release-day reaction together | +3.9% | 0.0013 (0.09 after counting all 74) |

Test 74 is worse than gross profit alone (+4.5%), so it adds nothing. Before costs, top minus bottom was +3.1% for test 73 and +2.1% for test 72, neither clear of noise, and trading costs of 1.5% to 2.6% a year took what was left. Test 71 could only be ranked in 93 of 127 months. It would have seen an edge of about 4.7% a year or more, so a smaller one is not ruled out.
Company health, top minus bottom (test 63), still passes after counting 74 tests (0.026).
Claude, 2026-12-28. Independent of Dot. Data through 2022 only. The report for cycles 1 to 6 is unchanged in README_cycles1to6_original.md.

**Decision: 70 main tests. Best candidate, now with strong outside support: small companies with high gross profit for their size (gross profit divided by total assets). +4.5% a year over similar small stocks after costs in 2012-2022 (p = 0.0003). The same effect shows in small stocks in university data from 1967 to mid-2012 (+8.3% a year top minus bottom, p = 0.00001) and in every period in between. Nothing is approved for trading. The 2023-2026 holdout is closed.**

## Trying to break it (cycles 18 and 19)
| Check | Result |
|---|---|
| Values against the SEC's own data service | 36 of 36 match, 4 not available |
| Rebuilt with separate code, plain returns inside industry groups | +4.1% a year after costs, z = 2.6 |
| Same, without industry groups | +2.2% after costs, z = 1.4 |
| Trailing-year gross profit in place of the latest quarter | +4.1% after costs |
| Every vanished stock loses 30% / 100% more | +4.1% / +3.9% |
| Without instruments (strongest industry) | +3.6% after costs, z = 2.8 |
| Without instruments, drugs and chemicals, and services | +2.6% after costs, z = 1.9 |
| Works inside industries | top beats bottom in 12 of 13 groups |

### Other decades, small stocks, before costs
| Gross profit by assets, university data (test 68) | Top minus bottom | Top minus average |
|---|---|---|
| 1967-1989 | +7.3% | +3.4% |
| 1990s | +9.2% | +5.2% |
| 2000 to mid-2012 | +9.6% | +3.5% |
| 1967 to mid-2012 (main) | **+8.3%, z = 4.4** | +3.8% |
| Mid-2012 to 2022 (this project's years, separate source) | +10.6% | +5.5% |

In the largest stocks the gap was only +3.2% (z = 1.8) over 1967 to mid-2012. That fits test 66: it is mostly a small-stock effect.
- Most years to 2010 are inside the study that published the effect (Novy-Marx, 2013), so they show it was there in small stocks, not that it was predicted. 2011-2022 comes after that study's data.
- **A close cousin failed** (test 67): operating profit by book equity in small stocks, 1963 to mid-2012, +1.8% top minus bottom, p = 0.12, and nothing for the top group. The effect belongs to gross profit by assets, not to "profitable companies" in general.

### Cheap stocks (tests 69 and 70)
Four cheapness measures together: +0.3% a year after costs, top minus bottom +3.1%, p = 0.12. Failed. Mixing cheapness with gross profit: +2.5% after costs, p = 0.039, worse than gross profit alone on the same companies (+3.4%). The simple rule stays.

### $10,000, 40 stocks, whole shares, checked every three months
| Start | End of 2022 | Growth a year | Worst fall | Average small stock |
|---|---|---|---|---|
| 2012-06 | $44,300 | 15.2% | -50% | $26,600 |
| 2012-07 | $32,400 | 11.9% | -49% | $27,000 |
| 2012-08 | $45,800 | 15.8% | -42% | $26,000 |

About 45 to 50 trades a year and $480 to $630 in costs over ten years. 40 random picks from the top fifth averaged 14.6% a year, with 80% of them between 12.1% and 16.9%, and all 100 beat the average small stock. No commission, taxes or price impact. The simulation knows the past years only.

## Gross profit in niche stocks (cycles 16 and 17)
Every month: rank US small stocks (trading $0.2M to $20M a day, $2+) by gross profit over total assets from their latest report. Buy the top fifth (about 230 stocks), sell when out of the top 40%. "Similar stocks" means industry, trading volume, momentum, 21-day return, volatility, price and beta are removed.

| 2012-07 to 2022 | Per year |
|---|---|
| Top fifth, after costs | **+4.5%**, z = 3.5 |
| Bottom fifth, before costs | -4.9% |
| Top minus bottom, before costs | +10.0%, z = 5.0, positive in all 11 years |
| 2012-2017 / 2018-2022, top fifth after costs | +2.5% / +6.7% |
| Bought 1, 5 or 21 days late | +4.6% / +4.5% / +4.4% |
| Double costs | +3.8% |
| Without drug and biotech companies | +3.8% |
| Trading under $1M / $1M to $5M / over $5M a day | +4.6% / +5.1% / +3.4% |
| Actual growth of the top / bottom fifth, after costs | 13.0% / 2.0% |
| Worst fall of the top fifth | -46% |

- Picked after seeing 12 single signals. Allowing for 90 looks (66 tests plus 23 single signals, rounded up), the chance of luck for the after-cost figure is about 2%. The true size is probably smaller than measured.
- **Not confirmed in stocks trading over $20M a day** (test 66): gap +1.0%, p = 0.30.
- It matches a published effect (Novy-Marx, 2013, data to 2010), so 2012-2022 comes after the data that study used.
- About 9 of 11 years beat similar stocks after costs. 2012 and 2021 were slightly behind.
- Holding fewer: 50 random stocks from the top fifth averaged +4.7% a year, trailed in 28% of single years and in 12% of three-year stretches. With 30: 33% and 19%.
- Not included: the effect of your own orders on the price, taxes, and market risk. It falls with the market.
- The one-time holdout plan is protocol/CANDIDATE_GP_ONE_SHOT.md. Not run.

## Company health score, 12 signals (cycle 16)
None of the 12 had been scored in this project before. Top minus bottom fifth +4.9% a year before costs, p = 0.0003, corrected for 66 tests 0.023, positive in both halves (test 63). **This passes the strict bar.** It is a ranking result, not a profit: buying the top fifth made only +1.0% after costs (test 64, p = 0.15), and shorting the bottom fifth costs trading and borrowing fees that would take much of the rest. In larger stocks the score did nothing (gap +0.5%). Averaged with the cycle 13 score: +2.1% after costs (test 65, p = 0.012, corrected 0.70).

## Eggs again (cycle 15)
- **Eggs and Cal-Maine, 2003-2022** (test 61): own the stock when the season-adjusted egg price rose over three months, short when it fell. +14.0% a year after costs against a small-stock basket, p = 0.06, positive in 2003-2011 (+19.6%) and 2012-2022 (+9.7%). One stock is too noisy: only an edge above about 23% a year would show up reliably. Interesting, not proven. Dot's frozen rule was not touched.
- **The same formula for every small producer**, 880 companies in 297 industries (test 62): buying after product prices rise made -0.2% after costs, p = 0.57. Companies whose product prices were falling lagged by 4.7% a year (shown only).

## The first sharper test (cycles 13 and 14)
One earlier candidate: a combined score of 11 filing signals, +2.45% a year over similar small stocks after costs (test 47, p = 0.0049, corrected p = 0.28 over 60 tests).

Earlier tests compared a few hundred to a few thousand event trades. This one ranks every eligible stock every month, holds the top fifth (about 390 stocks), and removes industry, trading volume, momentum, 21-day return, volatility, price and beta from each day's returns.

| Chance of catching a real 4%-a-year edge | Old test | Sharper test |
|---|---|---|
| Loose bar | 28% | over 99% |
| Strict bar | 2% | 87% |

The first version reached 72% on the strict bar and was corrected before any result was seen (protocol/CYCLE13_ADDENDUM2.md).

### Combined score, stocks trading $0.2M to $20M a day, 2012-07 to 2022
| | Extra per year over similar stocks |
|---|---|
| Top fifth, before costs | +3.45% |
| Top fifth, after costs | **+2.45%**, p = 0.0049 |
| 2012-2017 / 2018-2022, after costs | +2.1% / +2.9% |
| Bought 1 / 5 days late | +2.5% / +2.2% |
| Double costs | +1.4% |
| Bottom fifth, before costs | -3.4% |
| Top minus bottom, before costs | +6.8%, z = 4.1, positive in 9 of 11 years |

- Actual growth: top fifth 11.3% a year after costs, all eligible stocks 8.0% before costs, bottom fifth 3.1% after costs. All three fell almost 50% at the worst point. This does not protect against a crash.
- Losing years against similar stocks: 2017 (-2.4%), 2019 (-1.1%), 2020 (-6.9%).
- Mostly in the least traded stocks: +4.6% after costs under $1M a day, +2.5% at $1M to $5M, +0.4% above $5M. That is where the cost model matters most, and it leaves out the effect of your own orders on the price.
- Fake signals averaged +0.4% a year before costs, so up to that much may come from the method.
- Holding fewer stocks: 50 random picks from the top fifth made +1.7% a year on average, but luck moves a single year by about 8 points and it trailed in 40% of years.
- Alone, none of the 11 signals passes. Insider buying (-0.9%) and new 13D stakes (-2.6%) lost after costs. The strength comes from combining.
- The frozen rule "above zero without the best 1% of stock-months" fails at -5.2%. That rule was badly chosen: fake signals score about -7% on it before costs. Trimming the best and worst 1% together leaves the score 4.8 noise units above fake signals.

### Same score on stocks it had not been run on
- Trading over $20M a day (test 59): top fifth +0.5% before costs, p = 0.22, not confirmed. Bottom fifth -3.3% (z = -4.7). The score finds losers there, not winners.
- Trading $50,000 to $200,000 a day (test 60): only about 195 stocks qualify, too few to run. No answer.

### Limits
- Signals 1, 2, 5 and 6 were already known to look good in these years, so 2012-2022 is not a blind test of this score.
- Top minus bottom and the trimming check were shown only, not chosen in advance as the main result.
- The one test that could settle it is written and locked in protocol/CANDIDATE_S47_ONE_SHOT.md. It has not been run, and CANDIDATE_GP_ONE_SHOT.md is now proposed instead.

## How big an edge the earlier tests could see (cycle 12)
| Test | Needed to pass at p < 0.05 | Needed after correcting for many tests | Chance of spotting a real 4%-a-year edge, loose / strict |
|---|---|---|---|
| Insider cluster buys | 6% a year | 12% a year | 28% / 2% |
| Double earnings surprise | 6% a year | 12% a year | 28% / 2% |
| Cash earners | 7% a year | 13% a year | 21% / 2% |
| Company buyback offers | 17% a year | 32% a year | 11% / 1% |
| Unchanged reports | 3% a year | 6% a year | 67% / 15% |

Per-trade figures times four, to give a yearly rate. Edges that survive being published are often only a few percent a year, so most real ones would have been marked failed here. For I1 the likely range is -2.4% to +1.3% per trade: no sign of a gain, but a small one is not ruled out. All 14 ideas of cycles 7 to 9 taken together lean slightly positive (p = 0.21), which could be luck.

## I1 validation (cycle 7, test 31)
The rule did not change: three or more officers or directors each buy $10,000+ within 30 days, hold 63 trading days, stocks at $2+ trading $0.2M to $20M a day. Only the data got better.

| Step | Gap vs 20 matched stocks, 63 days |
|---|---|
| Cycle 6 setup rebuilt, bought at the open (cycle 6 reported +2.1%) | +2.0% |
| Same trades, bought at that day's close | +1.4% |
| Dead companies added, to events and comparison stocks | +0.6% |
| Private deals removed | -0.1% |
| After measured trading costs | **-0.5%, p = 0.71, 1,647 trades** |

2012-2017: +0.4% after costs. 2018-2022: -1.7%. Typical trade: -1.4%. Without the best 1% of trades: -1.1%. A second method (a daily portfolio of every event stock) gives +0.3% before costs, t = 0.4.

### 1. Survivorship
- SEC daily volume files list every listed US common stock from 2012, including ones that later died. DoltHub had no prices for 2,045 of the 4,020 stocks listed in 2012. SEC fails-to-deliver files, which carry closing prices, cover all but 30 of those.
- Event companies and comparison stocks now come from the same complete list. Prices within 5 days cover 97.3% of stock-days.
- Event stocks priced only by the SEC files (mostly companies that later disappeared) did -3.3%. Those are the trades the earlier tests could not see.
- Not covered: REITs, foreign companies and funds, which the SEC list leaves out. In cycle 6 those 332 trades made +0.4%, so nothing is hidden there.

### 2. Actual traded prices
- 3.7 million DoltHub closes checked against SEC prices: 96.6% match to the cent, 97.5% within 1%.
- 92 tickers showed another company's prices for part of their history. Those stretches were replaced.
- DoltHub's split table missed 135 reverse splits, for example Comstock Holding, 1-for-7, September 2015. They counted as gains in cycle 6, in event and comparison stocks alike.
- 34 of the 40 biggest winners agree with the SEC price at entry and exit. The other 6 have no SEC price nearby.

### 3. Private placements
92.4% of insider prices with a known daily range fall within 1% of it. Of 270,742 purchases, 58,842 were removed: a footnote about an offering, private deal, dividend plan or merger; a price outside the day's range; or three or more insiders paying the identical price that day. The frozen footnote words are broad. A narrower filter gives the same answer (-0.2%, p = 0.61). The removed events on their own: +1.5%, p = 0.16.

### 4. 4,586 vs 4,538 events
- 48 events were filed after 2022-11-29, too late for the shortest exit, so they were left out of the export: 4,586 - 48 = 4,538.
- One event is wrong in both counts: Apollo Medical, 2019-12-10, counted a company that was only a 10% owner. Correct: 4,585 and 4,537.
- Cycle 6 had one other false event (Benchmark Electronics, 2021-03-03): one person's ID written two ways. Fixed.

### 5. Costs, liquidity, winners, delays
- Costs come from the SEC's measured 2013 spreads, fitted on price, volume and volatility (R2 0.77). Average round trip 0.37%, less than the 1% assumed before. It leaves out price impact.
- Best 2% of trades removed: -1.9%. Best 5% removed: -3.7%.
- Delay, averaged by trade before costs: none +0.8%, 1 day +0.6%, 2 days +0.2%, 3 days -0.3%, 5 days -0.5%, 10 days +0.4%. Noise around zero.
- March and April 2020 gave 149 trades and the largest single winner. Without them: -0.5% after costs.
- Halvings that might be splits: counting all of them as splits gives -0.6%.
- Buying at the open would add about 0.7%. That still leaves roughly zero.

## The eight NEXT_SEARCH.md ideas (cycle 8, part A)
All eight were already run in cycle 6 and failed. They were repeated here with the same rules on complete data.

| Test | Idea | Trades | Before costs | After costs | p | Without best 1% |
|---|---|---|---|---|---|---|
| 31 | Insider cluster buys | 1,647 | -0.1% | -0.5% | 0.71 | -1.1% |
| 32 | Double earnings surprise | 2,155 | +1.8% | +1.4% | 0.08 | +0.5% |
| 33 | Backlog growth | 1,036 | -0.4% | -0.7% | 0.70 | -0.4% |
| 34 | Spin-offs | 58 | +0.5% | +0.2% | 0.43 | -1.4% |
| 35 | Early filers | 4,686 | +0.3% | 0.0% | 0.49 | -2.9% |
| 36 | Unchanged reports | 10,681 | +0.1% | -0.2% | 0.63 | -0.9% |
| 37 | Shrinking share count | 3,169 | +0.2% | -0.1% | 0.51 | -1.1% |
| 38 | New 13D stakes | 1,672 | +0.5% | +0.1% | 0.43 | -2.9% |

## New ideas (cycles 8 and 9)
| Test | Idea | Trades | Before costs | After costs | p | Without best 1% |
|---|---|---|---|---|---|---|
| 39 | Cash earners: operating cash flow high and above net income | 1,268 | +2.6% | +2.3% | 0.016 | -0.1% |
| 40 | First dividend | 290 | -2.1% | -2.5% | 0.93 | -3.2% |
| 41 | Company offers to buy back its own shares | 89 | +5.7% | +5.2% | 0.031 | +1.3% |
| 42 | Hidden buying, from SEC hidden-order data | 4,603 | +0.3% | -0.2% | 0.64 | -0.9% |
| 43 | Federal contract jump | 85 | +0.3% | -0.1% | 0.49 | -1.7% |
| 44 | Small-holder priority in buyback offers | 131 | +1.0% | +0.6% | 0.32 | +0.1% |

The first columns average by month; the last averages by trade. To pass, p has to survive the correction for 44 tests. The best new one, cash earners, goes from 0.016 to 0.62.

- **Cash earners** depends on a few winners. The typical trade loses 0.3%.
- **Double earnings surprise** is the steadiest: positive in 2012-2017 (+0.7%) and 2018-2022 (+2.1%), still +1.9% before costs when bought five days late, t = 2.7 in the portfolio method. It is a well-known effect and p = 0.08 is not a pass.
- **Company buyback offers** has only 89 trades, and most of the gain is after 2017.
- **Small-holder priority**: many offers must buy out holders of under 100 shares in full. Buying 99 shares and accepting the offer made 2.1% in 24 days on average and won 79% of the time. Similar stocks rose too, so the gap is not significant. It earned about $573 a year in total, or $76 if a broker charges $39 per offer (my assumption). One withdrawn offer, MGM in February 2020, lost about two thirds.

## Oil-tank owners (cycle 10, test 45)
Idea from a YouTube video the owner sent (LosingLoonies, satellite photos). Buy PAA, OKE, EPD, ET and ENB when the government's weekly Cushing number rises, short them when it falls. Tested by trading after the number is public.

| Period | Rule, per year after costs | Just holding the five | p |
|---|---|---|---|
| All, 2011-06 to 2022 | +14.8% | +13.4% | 0.032 (corrected: 1.00) |
| 2015-2022, years the video also used | +22.4% | +11.0% | 0.028 |
| 2011-06 to 2014, years it did not use | -2.1% | +18.8% | 0.44 |

Failed. It works in the years that suggested it and not in the others, although 3.5 years is too short to be sure. Without the best 1% of weeks it makes 2.6% a year. Yearly figures are average weekly results times 52, not compounded. Knowing the number a week early did not help (-4.8% a year), so satellites would add nothing. Borrowing costs for shorting are left out.

## Cash takeover offers (cycle 11, test 46)
A repeat of a published result (Mitchell and Pulvino, 2001, about 4% a year on 1963-1998 deals). Buy the target the day after a cash offer for all shares is filed, if it trades below the offer. 169 deals, 2012-2022.

- After costs: +0.05% per deal in 28 days, 57% winners. Portfolio: 1.0% a year against 0.8% in Treasury bills. Gain above bills not explained by the market: 0.0% a year, p = 0.51.
- By the time the offer is filed, the average gap left is 1.2%, and 123 other targets already traded at or above the offer.
- One failed deal, TherapeuticsMD in 2022, lost 46% and wiped out dozens of small wins.
- Shown only, picked after seeing results: deals with a 1% to 5% gap made +1.1% and won 26 of 27; targets trading over $5M a day made +1.0% (t = 2.1).

## Files
protocol/ plans and hashes, each written before scoring; code/ c7_*, c8_*, c9_* are new; results/all_70_primary_tests.csv has every main test (earlier versions are kept); results/before_price_fix/ has the figures from before the cycle 12 price fix; results/cycle7_insider_trades.csv and cycle9_offers.csv list every trade; FAILURES.md; HOLDOUT_EXPOSURE.md; NEXT_STEPS.md; sources.csv. Prices are not included; the scripts expect them at the paths at the top of each file.
