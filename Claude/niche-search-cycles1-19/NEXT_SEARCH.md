# DONE. All eight ideas were run in cycle 6 and repeated on complete data in cycle 8. None passed. See README.md and NEXT_STEPS.md.

# Next search: wide tests across thousands of small stocks
Needs direct access to www.sec.gov, data.sec.gov, api.fda.gov and www.dolthub.com. Check that first. If a site is still blocked, say which one and stop.

## Fixed rules
- Data through 2022-12-31 only. 2023-2026 stays closed. It has not been approved for any test.
- One written plan with one main test per idea, hashed before any return is seen. Failed ideas stay failed: no second version with new thresholds.
- 22 main tests are already used (results/all_primary_tests.csv). Every new one adds to that count. Dot has 50 more.
- Compare with matched stocks on size of trading and past return. Report after 1% and 2% round-trip costs. Report the median trade, the share of gain from the best 1%, and results with a 5-day delay.
- Filter on prices as traded that day, never on split-adjusted prices.
- Stay polite to public sites: SEC allows at most 10 requests a second.
- No purchases, brokerage connections or trading.

## Prices
- code/build_prices.py rebuilds the price panel from two public GitHub repositories (alm0421/alm0421 and Uwater1/csv) and drops everything after 2022 before saving. Usage: build_prices.py ALM_FOLDER UW_FOLDER OUTPUT_FILE. Look at nothing after 2022 in the downloads, and ask before deleting them.
- That panel holds almost only companies still listed. DoltHub post-no-preference/stocks adds companies that disappeared after about 2019. Treat 2020-2022 with those added back as the trustworthy sample. A result that fails there is rejected.
- scripts use fixed paths at the top of code/engine.py; change them first.

## Ideas, in order
1. Insider cluster buys (I1), unchanged, with all delisted companies from 2020 on for events and comparison stocks alike.
2. Earnings drift: small companies whose earnings and revenue both beat the same quarter a year earlier by the most, using first-filed numbers and real filing dates from SEC Financial Statement Data Sets.
3. Backlog and deferred revenue growing faster than sales.
4. Spin-offs: new companies from Form 10-12B, bought after the first month of trading.
5. Filing timing: reports filed much earlier or later than the year before, and late-filing notices.
6. Big wording changes in annual and quarterly reports.
7. Companies shrinking or growing their share count.
8. First-time activist stakes (Schedule 13D).

## When to stop
If none of these eight passes after correction, costs and the 2020-2022 check, the answer is that free public data did not give us an edge. Say so and stop.
