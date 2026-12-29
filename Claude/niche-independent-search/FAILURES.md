# Every failure, limit and correction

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
