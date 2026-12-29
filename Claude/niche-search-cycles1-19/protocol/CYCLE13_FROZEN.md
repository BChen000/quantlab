# Cycle 13 frozen protocol, 2026-12-28, written before any signal was scored in this engine
Aim: a test that can see a real edge of 4% a year. Cycles 5 to 11 could not (see README, cycle 12).

## Gate: sensitivity comes first
Before any real signal is scored, 300 fake signals are run (each stock gets the full signal history of another random stock). Their spread is the noise. The real test runs only if a true 4%-a-year edge would pass the strict bar at least 80% of the time. A planted 4% edge must also be found.

## Engine
- Stocks: SEC list of US common stocks, dead ones included, price $2+, 60-day median dollar volume $0.2M to $20M, 127 days of history. Prices from the cycle 12 fixed panel. 2012-07 to 2022-12.
- Each day, every stock's return is regressed on what was known the day before: industry (SIC), dollar volume, 126-day return, 21-day return, 60-day volatility, price and beta. What is left over is the stock's own move. Daily returns are capped at +100%.
- Every 21 trading days all eligible stocks are ranked on a score using filings public by the previous day. The score has the same controls removed.
- Hold the top fifth, equal weight. A stock is sold only when it falls out of the top 40%. Trades at the close, returns from the next day.
- Result: yearly average leftover return of the held stocks, which is the extra return over similar stocks. Cost: half the modelled spread on every dollar traded.

## Score (one main test, number 47)
Average rank of these 11 signals, equal weight, missing ones left out, at least 3 needed. They are all the rankable ideas from cycles 5 to 8, including the ones that lost money. Signs are the original ones. Nothing is dropped or reweighted.
1 change in quarterly net income over a year, by assets; 2 revenue growth over a year; 3 growth in deferred revenue, by assets; 4 shrinking share count; 5 operating cash flow by assets (10-K); 6 operating cash flow minus net income, by assets (10-K); 7 filed earlier than a year ago; 8 report changed little from a year ago; 9 number of different insiders buying on the open market in 90 days; 10 a new 13D stake in 90 days; 11 rise in hidden-order share (90 days after quarter end).
Quarterly signals last 130 days, yearly ones 400, hidden orders 95. First dividends, buyback offers, spin-offs and contract jumps are too rare to rank.
Known beforehand: signals 1, 2, 5 and 6 looked better than the rest in cycles 6 and 8. This is a sharper look at the same years, not new data.

## Also counted
Each signal alone, tests 48 to 58. 58 main tests in total.

## Pass
Test 47: after-cost result above zero with p from the fake-signal noise surviving Holm over all 58, above zero in 2012-2017 and 2018-2022, and above zero without its best 1% of stock-months. Single signals: same bar.
Shown only: before costs, double costs, one day late, five days late, long minus short, by year, worst drop, and results by dollar volume.
