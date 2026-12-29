# Independent alpha search, cycle 6 frozen protocol: eight wide tests
Written 2026-12-28 before any cycle 6 event was joined to a price. 22 main tests are already spent; these eight make 30. Failed ideas get no second version.

## Prices
DoltHub post-no-preference/stocks, daily prices as traded, 2011-01-03 to 2022-12-30, with its split and dividend tables. It includes companies that later disappeared only from about 2019. 2019-2022 is therefore the clean sample. Splits missing from its table are detected as one-day price ratios within 3% of a common split ratio (2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30, 35, 40, 50, 100 to 1, either way, and 3 to 2) that persist over the next 5 days, and are treated as splits.
Tickers are tied to companies by the ticker each company itself wrote on insider forms at the time (SEC insider data), so reused and changed tickers are handled as of the date. Only tickers that appear there are used, which leaves out funds.

## Trade, same for all eight unless stated
Universe at entry: price as traded $2 or more; trailing 60-day median dollar volume $0.2M to $20M; at least 127 trading days of history.
Buy at the first open after the public date. Sell at the open 63 trading days later. If the stock stops trading first, exit at its last close; if that close is under $1, take off a further 30%. Dividends are included.
Comparison: 20 stocks from the same day and universe without the same signal in the previous 180 days, nearest in log dollar volume and trailing 126-day return (standardized).
A company can have one event per 90 calendar days (180 for idea 1).
Entry months need three events or are merged into the next.

## Ideas, all with expected direction +
1. Insider cluster buys. Exactly cycle 5's I1 definition.
2. Double earnings surprise. 10-Q filings. Net income change from the same quarter a year earlier divided by total assets, and revenue growth from the same quarter a year earlier, both read from the same filing. Event when both are above the 80th percentile of all 10-Qs filed in the previous calendar quarter. Revenue at least $5M in the year-earlier quarter.
3. Backlog. 10-Q and 10-K filings. Deferred revenue (contract liabilities; deferred revenue if absent) now minus the company's own value a year earlier from its earlier filing, divided by total assets a year earlier. Event when above the 90th percentile of the previous calendar quarter. Deferred revenue must be at least 1% of assets a year earlier.
4. Spin-offs. First Form 10-12B of a company. Buy at the open 21 trading days after its first trading day, which must fall within 365 days after the filing. No history rule; price and 20-day dollar volume rules apply. Matched on dollar volume only.
5. Early filers. 10-Q or 10-K filed at least 7 calendar days sooner after period end than the same report a year earlier.
6. Unchanged reports. Share of XBRL tags in a 10-Q or 10-K that also appear in the same report a year earlier (Jaccard similarity of the two tag sets). Event when above the 80th percentile of the previous calendar quarter. This stands in for reading the full text, which would mean tens of gigabytes from the SEC's site.
7. Shrinking share count. Cover-page shares outstanding 3% to 30% below the company's figure a year earlier. Dropped if a split falls in between.
8. New large stakes. First Schedule 13D (not amendments) on a company; used only when exactly one company in the filing has a ticker.

## Main test and passing
Main test: mean monthly gap over matched stocks, all entries 2011-2022, one-sided placebo p from 2,000 draws in which each event is swapped with a random one of its own matched stocks.
An idea passes only if all hold: Holm p < 0.05 over all 30 main tests; in the clean 2019-2022 sample the gap after 1% round-trip cost is above zero with placebo p < 0.10; right sign in 2011-2018 too; no month above 25% of the total.
Reported for each: 1% and 2% costs, median trade, share of gain from the best 1%, entry 5 days later, 21-day hold.
If nothing passes, the search stops, as set out in NEXT_SEARCH.md.
Nothing after 2022-12-30 is read.
