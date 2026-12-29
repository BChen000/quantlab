# Cycle 11 frozen protocol, 2026-12-28, written before any return was computed
## Test 46: cash takeover offers (merger arbitrage)
Different kind of question. Tests 1 to 45 looked for something new. This one repeats a published result on later years: Mitchell and Pulvino (Journal of Finance, 2001) report about 4% a year above what risk explains, after costs, on 1963-1998 deals. Holders sell after the offer rather than wait and risk the deal failing. The buyer is paid for taking that risk.
Because the claim is old and specific, its own p counts as evidence here. The Holm figure over 46 tests is shown too, and the old pass mark is not changed for tests 1 to 45.

- Events: every SC TO-T filed 2012-01 to 2022-06 whose subject company is a listed US common stock in the SEC list. Subject company comes from the filing header.
- Keep offers for all outstanding shares in cash. Drop offers for part of the shares, exchange offers, and offers with no readable price.
- Buy at the close of the first trading day after filing if that close is below the offer price and at least 50% of it, median dollar volume over 60 days is at least $0.2M, and price is at least $1.
- Sell at the last traded price if the stock stops trading, or at the close 126 trading days after entry. No use is made of whether the deal later succeeded.
- Cost: half the modelled spread each way.
- Portfolio: equal weight across open deals, at most 10% of the account in one deal, the rest in 3-month Treasury bills.
- Main figure: yearly gain above Treasury bills after costs that the small-stock basket does not explain (daily regression, Newey-West errors, 5 lags), 2012-07 to 2022-12. One-sided p.
- Passes as a replication if p < 0.05, positive in 2012-2017 and 2018-2022, and positive without the best 1% of trades.
- Shown: average and median trade, share of winners, days held, worst trades, worst drop, largest number of deals open, results at double cost and one and three days late, and by size of the gap to the offer price.
