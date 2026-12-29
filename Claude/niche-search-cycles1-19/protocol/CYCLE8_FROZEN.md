# Cycle 8 frozen protocol, 2026-12-28, written before any of these was scored
Cycle 7 result known at this point: I1 failed (test 31). Same survivor-free prices, same entry (close of the first trading day after the public date), 63-day hold, 20 matched stocks, SEC-based spread costs and placebo p as cycle 7. Entries 2012-07 to 2022-09. Each line is one main test and each is counted: tests 32 to 43, 43 in total.

## Part A: seven NEXT_SEARCH.md ideas repeated on better data, rules unchanged
These failed in cycle 6 on prices missing up to half of the listed companies. Repeating them shows whether the missing companies hid anything. No threshold changes. Event lists are the cycle 6 lists. Spin-offs and 13D filings are remapped to tickers with the SEC ticker history, because cycle 6 kept only companies DoltHub knew.
32 double earnings surprise; 33 backlog growth; 34 spin-offs (bought 21 days after first trading); 35 early filers; 36 unchanged reports; 37 shrinking share count; 38 new 13D stakes.

## Part B: five new independent ideas
39 Cash earners. 10-K where operating cash flow over total assets is above the 80th percentile of the 10-Ks filed in the previous calendar quarter, and operating cash flow exceeds net income. Why: buyers look at earnings and miss the quality of the cash behind them.
40 First dividend. A 10-Q or 10-K showing a common dividend above zero, by a company with at least 6 such reports in the previous 730 days and no dividend in any of them. Why: a new dividend is a costly promise, and few analysts cover these stocks.
41 Company offers to buy back its own shares. First SC TO-I in 180 days whose document offers to buy common stock for cash. Offers for options, warrants, notes, preferred or fund shares are dropped. Why: management is buying in size at a premium.
42 Hidden buying. SEC MIDAS hidden volume share for the quarter minus its average over the previous 4 quarters, above the 90th percentile of all stocks that quarter. Traded 90 days after quarter end because the SEC publishes late. Why: large patient traders hide their orders.
43 Federal contract jump. Federal contract dollars signed in a quarter (USAspending, contract types A to D) minus the average of the previous 4 quarters, at least 5% of the last reported total assets. Recipient name must equal an SEC company name after removing suffixes such as INC and CORP, and match only one company. Traded 100 days after quarter end because defense awards appear 90 days late. Why: small contractors' awards are public before they reach revenue.
Repeat events by the same company need a 90-day gap (180 for 41).

## Pass mark
Holm p < 0.05 over all 43 main tests on the after-cost gap, above zero after costs in both 2012-2017 and 2018-2022, and above zero without the best 1% of trades. Anything that passes gets a one-shot plan written, not run. The 2023-2026 holdout stays closed.
Fewer than 100 trades counts as too few to judge, still counted as a test.
