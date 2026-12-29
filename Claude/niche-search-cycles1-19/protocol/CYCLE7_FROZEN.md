# Cycle 7 frozen protocol: independent validation of I1 cluster insider buying
Written 2026-12-28 before any cycle 7 trade was scored. I1 already failed in cycle 6. This is a validation with better data, not a rescue: the rule's thresholds do not change. It adds 1 main test (31 in total). All earlier results stay as published.

## Survivor-free data, 2012-01 to 2022-12-30
- Which stocks existed: SEC MIDAS "Metrics by Individual Security", every listed stock each day, type Stock only. It covers companies that later disappeared.
- Volume: DoltHub total volume where present, else MIDAS exchange volume scaled by the median ratio of the two in the same quarter.
- Price as traded: DoltHub daily close where present, else the price in the SEC fails-to-deliver files, which list a closing price for each stock with a fail. The date offset is set by comparing with DoltHub before scoring. A price may be carried at most 5 trading days.
- Splits: source table, plus the cycle 6 rule. Dividends where the source has them. Missing dividends for dead companies make results slightly worse, not better.
- A stock is delisted when it leaves MIDAS and has no later price under any ticker with the same CUSIP. It exits at its last price; if that is under $1, a further 30% is taken off.
- The comparison stocks come from the same survivor-free list.

## Open-market buys only
A Form 4 code P covers open-market and private purchases. A purchase is dropped as not open-market if any of these hold:
(a) a footnote on the filing mentions a private placement, public or registered offering, underwriter, subscription, purchase agreement, directed shares, rights offering, conversion, merger, reinvestment or purchase from the issuer or company;
(b) its price is more than 1% outside that day's low-high range where the range is known;
(c) three or more insiders of the company report the same price to the cent on the same trade date.
The I1 rule is then applied unchanged to what is left.

## Trade
Universe as before: price $2+, 60-day median dollar volume $0.2M to $20M, 127 trading days of history. Buy at the close of the first trading day after the filing date, because dead companies have no opening price here. Sell at the close 63 trading days later.
20 matched stocks by dollar volume and trailing 126-day return, none with an I1 event in the previous 180 days.

## Costs
The SEC's measured 2013 spreads by stock are fitted on dollar volume, price and volatility, and the fit is applied to every trade. Round-trip cost = one full spread, floor 0.10%. This leaves out price impact.

## Main test and pass mark
Mean monthly gap over matched stocks after each trade's own estimated cost, all entries 2012-07 to 2022-09, one-sided placebo p from 2,000 draws. Pass: Holm p < 0.05 over all main tests to date, gap after costs above zero in both 2012-2017 and 2018-2022, and still above zero without the best 1% of trades.

## Reported with it, not used to pass
Each data fix one at a time; removed purchases scored on their own; entry at the open, and 1, 2, 3, 5 and 10 days late; best 1%, 2% and 5% removed; median; cost at the 75th percentile; largest winners checked by hand against a second price; how far delisted companies move the result.
