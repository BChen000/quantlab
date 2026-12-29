# Every failure, limit and correction

## Cycle 6, eight wide tests: all failed
- The insider lead from cycle 5 did not hold up. Its earlier score leaned on prices that left out most failed companies.
- 2011-2018 results are still flattered, because the price source has few delisted companies before 2019.
- Spin-offs had only 67 usable trades, 22 of them in the clean years. That is too few to judge.
- "Unchanged reports" used the overlap of data tags, not the wording itself. It is a stand-in for the idea.
- 13D notices mix activists with passive holders.
- Missing splits had to be detected: 946 came from the source's table and 577 were added by rule. Of those added, 364 were confirmed by a second price source. A wrong call would distort single trades.
- Costs of 1% and 2% are assumed. Many of these stocks cost more to trade.
- Small edges, about 1% to 1.5% per trade before costs, could still be hidden. After costs they would be worth little.
- Two data rules changed after seeing the raw inputs and before any score: split detection, and the share-count source for idea 7.
- The per-trade and industry checks were run after the main results and prove nothing by themselves.

## Cycle 5, insider buying
- I2 (big CEO or CFO buys) failed: adjusted p = 0.13, +1.1% after 2014, +0.4% in 2020-2022.
- I1 (cluster buys) passed but is unconfirmed. The median trade beat its matches by 0.8% before costs, 52% of trades beat them, and the best 1% of trades supply 55% of the total gain.
- Survivorship. 10,174 cluster buys were found; 4,586 are at companies still listed. The rest could be checked only from 2020, when DoltHub's price data starts to include companies that later disappeared.
- The delisted check is approximate. It uses every third trading day, so entries can be up to two days late, and ignores dividends. Of 507 delisted-company events, 182 could be used, 53 had no price, 138 had too little history and 134 were outside the price or volume limits. The comparison stocks are still survivors, which works against the rule.
- With delisted companies included, 2020-2022 is not significant after costs (t = 1.0), and the average trade earns +0.1%.
- Flaw found after scoring: prices are adjusted for later reverse splits, so some stocks really under $2 passed the $2 filter. That uses future information. The insiders' own purchase prices identified 390 such events, 98 of them among the scored trades. Removing them moved the gap from 2.6% to 2.5%. The same flaw remains in the comparison stocks.
- Most of the gain is in stocks already down over 30% (+7.5%), where missing failed companies matter most. In 2020-2022 the delisted ones in that group did 1.7% worse than their matches.
- Five days' delay cuts the gap to +1.1%.
- The t-value alone overstates confidence, so the placebo p is used.
- Dropped plan: price every missing company one by one (too slow).

## Failed hypotheses
All 12 return tests: A, B, C, D, E, F, G, H, J, K, L, B2.
Revenue tests that failed: A, B, H outright. C, D, K and B2 looked good at first and failed the stricter checks:
- C (RICK): adjusted p = 0.46. Without 2020-21 the raw p is 0.12, so COVID drives it.
- D (snow): p = 0.0006 as frozen. PLOW and CMP share the same snowfall, so there are 24 separate quarters of evidence, not 46. Strict p = 0.006, adjusted 0.12. A second check that keeps the time order gives p = 0.083.
- K (deaths at SCI, MATW): right direction, strict p = 0.058.
- B2 (device reports): p = 0.0005 as frozen, adjusted 0.0095. Comparing companies inside the same quarter gives p = 0.12, so most of it is the shared COVID swing.

## Limits on the one survivor (E, deaths and CSV revenue)
- From 2016Q4 it uses final CDC counts, not the counts first published. That can flatter it. Using only periods through 2016, correlation 0.37, p = 0.049, 22 quarters.
- A second check that keeps the time order gives p = 0.022, weaker than the 0.0006 headline.
- One company, 45 quarters. The replication at SCI and MATW was weaker.
- The benchmark is "growth stays the same", not analyst forecasts.

## Ideas dropped before scoring
- Rival imports (IIIN, UFI, CULP): the Census API now requires a registered key. No account was made.
- Stratus Properties: only checked that its Texas venue records exist. Not tested.
- IRMD never had enough device reports (fewer than 12 usable quarters), so it dropped out of family B's score.

## Data weaknesses
- Survivorship: the price panel holds almost only companies still listed (71 of 8,434 end before December 2022). Delisted names are missing. This flatters results, and they still failed.
- Company choice: a model with general knowledge of 2010-2026 picked these names. Not blind.
- FDA and Texas data are today's versions. Late reports, corrections and merged records may differ from what was visible then. Texas posting dates are not documented; I assumed the month-end after the 20th filing deadline.
- FDA drug files have listed posting dates only from 2019Q1. Before that I assumed 180 days after quarter end. FDA's page returned 404 in the browser; the dates come from a stored copy.
- Prices come from two public GitHub repositories with no independent certification. Trades assume a fill at the open. Costs are assumed, not measured.
- The benchmark is my own small-stock basket, also made of survivors. No SPY or protected benchmark was used.

## Corrections made along the way
- RICK's revenue for the quarters ending 2012-12-31 and 2014-12-31 repeats the prior year in SEC data. Fixed by a written rule before scoring.
- A launch rule (20 reports in six quarters) was added after seeing raw counts and before scoring.
- My first trade-notice filter dropped valid rulings. Fixed before scoring.
- A corrupt Minneapolis snowfall record was removed by the frozen missing-data rule.
- The shared-signal problem in D, K and B2 was found after scoring. Both versions of p are shown.
- Cycles 3 and 4 were designed after seeing earlier results and are counted in the correction.
- Cycle 4's revenue test ran inside the browser, so its row-level data is not in this package. Its return test is.

## Process
- A folder delete was blocked by a safety check, so a public oil and gas price download with months after 2022 is still in my workspace. Only months through 2022 were used.

# Cycles 7 to 9
## Failed
All 14 new main tests (31 to 44). Figures are in README.md.

## Errors found in earlier cycles
- Cycle 5 and 6 results for I1 were too high. Missing dead companies, private deals counted as open-market buys, and entry at the open explain the difference.
- The cycle 6 split check accepted some price falls as splits when no second source existed. Tested on known splits with closing prices, that rule is right only 8% to 17% of the time. It is no longer used.
- 135 reverse splits are missing from DoltHub's table and counted as gains in cycle 6.
- The cycle 5 result (test 1) still shows a corrected p of 0.022 in the 44-test table. It is superseded: the same rule on complete data has p = 0.71.

## Weak points in cycles 7 to 9
- Entry is at the close, because dead companies have no opening price in the SEC files. Cycle 6 bought at the open.
- SEC-only prices exist only on days with a failed delivery. Prices up to 5 days old are used for exits and rankings, never for entries.
- Dividends are missing for companies DoltHub does not cover, about 17% of I1 trades. That lowers event and comparison returns alike.
- 739 halvings could be splits or crashes. They are treated as crashes. The other extreme changes I1 by 0.1 point.
- Spreads were measured in 2013 only. The model adjusts for volatility, but March 2020 costs are probably too low.
- 1,329 I1 events had no listed common stock on the day: 876 REITs, foreign companies, funds and over-the-counter stocks; 254 not listed that day; 199 with no usable ticker.
- Test 34 kept 58 trades and test 43 kept 85. Too few to judge.
- Test 43 matches company names exactly, so contracts won by subsidiaries are missed. USAspending shows today's corrected totals, not the first published ones.
- Test 41 was seen before test 44 was written. Test 44 uses the same events with a different trade.
- For 44, the script missed or misread many final prices, so 89 of 150 offers were read by hand before any return was computed. Five have no final price in the filings I read: Silgan 2012 and 2015, Actua 2016, PROG 2021 and SLM 2021. Four of them were scored, sold at the market price after the deadline.
- The buy-at-open side figures had a bad opening price in test 36. A guard was added and everything was rerun. No main result changed.
- Patent data (PatentsView) refused access, so that idea was dropped and not worked around.

# Cycle 10
- Test 45, oil-tank owners, failed the correction for 45 tests and failed in 2011-2014.
- The first run used two wrong splits (ET, March 2020; EPD, August 2014). Fixed. The result moved from +14.3% to +14.8% a year. The first run is in results/cycle10_first_run.json.
- The ET error came from the cycle 6 split rule and was also in the cycle 6 prices.
- The video's Trump-post strategy was not tested. It needs minute-by-minute S&P 500 prices from 2025 and 2026, which are inside the closed holdout and use a protected benchmark.

# Cycles 11 and 12
- Test 46, cash takeover offers: no gain above Treasury bills.
- Price bug found: SEC fails files repeat stale prices after a stock stops trading. 1,366 of 3,671 endings were affected and 13% of those were off by more than 5%. Fixed everywhere and tests 31 to 44 and 46 rerun. No conclusion changed, and no main figure moved by more than 0.02 points except test 46. Earlier figures: results/before_price_fix/.
- Test 46 first run (+0.2% a year) included SuperValu, an offer for only 30% of the shares, and three buyouts with stale exit prices. Both errors fixed: one had helped the result, the other had hurt it.
- Low power: see README.md. Calling small positive results "failed" was too strong. They are unproven.
- Test 46 enters after the formal filing. Offers are usually announced earlier, when the gap is wider. That version is not tested.

# Cycles 13 and 14
- The combined score (test 47) misses the strict bar over 60 tests. All 11 signals alone fail.
- Not confirmed for buying in heavily traded stocks. The thin-stock check could not run: the engine needs 200 ranked stocks and only about 195 qualify.
- First sensitivity gate failed at 72% and was fixed before any result was seen. Both versions are kept.
- The best-1% rule in CYCLE13_FROZEN.md could not have been met by any broad portfolio of this kind. It is reported as failed.
- Daily gains are capped at +100%. Without the cap, top minus bottom goes from 6.8% to 6.6% a year.
- Industry codes are the latest on file through 2022, not the code on each date.

# Cycles 15 to 17
- Test 61, eggs and Cal-Maine: p = 0.06. Not proven; one stock cannot settle it.
- Test 62, product prices for all small producers: no gain from buying.
- Test 64, company health top fifth after costs: p = 0.15.
- Test 65, both scores together: misses the strict bar.
- Test 66, gross profit in larger stocks: not confirmed.
- Producer prices are final figures from FRED, not first releases. Industry matching uses a 1987 to 2002 code table, so some companies get a rough match.
- Signals 3 (receivables) and 10 (net operating assets) had the wrong sign in this sample.
- cycle15_eggs.json: one line was first mislabelled "same month reaction". It is the rule run one month early, before the price is public. Label fixed, number unchanged.

# Cycles 18 and 19
- Test 67, operating profitability by book equity, small stocks, 1963 to mid-2012: failed.
- Test 69, cheapness: failed. Test 70, cheapness with gross profit: worse than gross profit alone.
- Without industry groups the plain version of the gross profit rule is weaker (+2.2% after costs, z = 1.4). Ranking inside industries matters.
- In the first half (2012-2017) the after-cost gain is smaller everywhere: +1.5% to +3.2% depending on the version, and not significant alone.
- One start month of the $10,000 simulation did clearly worse (11.9% against 15% to 16%). With 40 stocks, timing luck is large.
- The first cheapness run had no share counts and produced nothing. Fixed before any result.
- Market value uses average shares from the report, so a split between report and ranking day gives a wrong value for some stocks.

## Cycle 20 (tests 71 to 74)
- 71 Similar companies reported first: -2.1% a year after costs. Before costs +0.5%.
- 72 Own release-day reaction: +0.1%. Zero one day late, -0.4% five days late.
- 73 Bigger neighbours moved: -0.5%. Turnover of about 60% a month cost 2.4% a year.
- 74 Gross profit with release-day reaction: +3.9%, below gross profit alone.
