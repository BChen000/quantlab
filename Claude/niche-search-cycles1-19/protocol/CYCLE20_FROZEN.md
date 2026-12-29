# Cycle 20, fixed before any result. 2026-12-28
New data: the date of every earnings release (8-K item 2.02) from SEC full-text search, 2011-03 to 2022-12. Earlier cycles used the later 10-Q or 10-K date. Nothing after 2022-12-31 is requested.
Idea source: Dot's cycles 5 to 19 kept asking whether the first company to report predicts the next (CVR and LSB, Regal and Cinemark). That was tried on a few pairs, on sales only. Here it is asked of every small stock, on returns.

Release reaction = the stock's leftover return (engine of cycle 13) summed over the trading day before the release date, the day itself and the day after. A release is usable from two trading days after its date. Releases of the same company within 20 days of an earlier one are ignored.

Tests (four, numbers 71 to 74). Each is the top fifth after costs, bought and held as in cycle 13, $0.2M to $20M a day, 2012-07 to 2022-12.
71. Similar companies reported first. For a stock with no release in the last 45 days but one in the last 200: the average release reaction (each capped at 25%) of companies with the same 4-digit industry code that released in the last 30 days. At least 2 of them, any size. Measured without the industry adjustment, because the news is about an industry.
72. Own release reaction, used for 95 days.
73. Bigger neighbours moved. For each stock: the average 21-day leftover return of same 4-digit industry stocks that trade more dollars than it does. At least 2. Measured without the industry adjustment.
74. Gross profit and own release reaction, average of the two ranks, stocks with both. This does not change the locked gross profit plan.

Noise: the larger of the Newey-West error and the spread of fakes. Fakes are 150 stock shuffles and, because 71 and 73 move whole industries together, all time shifts of the signal from 6 to N-6 rebalances.
Before results: print the smallest edge each test can see.
Pass on the strict bar: Holm over all 74 tests. Worth a look: p below 0.05, positive in both halves (to 2017, from 2018).
Also reported, not counted: top minus bottom, the other industry setting, one day and five days late, double costs, by size.
