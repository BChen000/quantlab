# Independent alpha search, cycle 5 frozen protocol: insider buying in small stocks
Written 2026-12-27/28 after cycles 1-4 failed. No insider event, count or return had been joined to a price when this was written. The number of tests so far (20) carries forward: "keep trying" makes a lucky pass more likely, so the bar rises with each new test.

Data. SEC Insider Transactions Data Sets, 2006Q1 to 2022Q4, as filed. Original Form 4 only. Open-market purchases of common stock (code P, acquired), positive shares and price. Public on the filing date. A late filing is dated by its filing date, not its trade date.

I1. Cluster buy. Three or more different officers or directors (people who are only 10% owners do not count) whose purchases each total at least $10,000 and were filed within 30 calendar days. Joint filings count as one insider. The event is the filing date that completes the third insider. After an event the same issuer cannot have another for 180 days.
I2. Big top-executive buy. A chief executive or chief financial officer buys at least $100,000 in one filing, with no purchase filed by the same person at the same issuer in the previous 365 days. Same 180-day rule. Events before 2007 are dropped because the look-back year is not covered.
Why it might be missed: thousands of filings a week, small companies, positions too small for large funds.

Tradable universe at entry: price $2 or more, trailing 60-day median dollar volume $0.2M to $20M.
Trade: buy at the first open after the filing date, sell at the open 63 trading days later. Cost 0.5% per side.

Primary statistic, one per hypothesis: event return minus the average of 20 matched stocks, chosen on the entry date from the same universe with no event in the previous 180 days, nearest in log dollar volume and trailing 126-day return (both standardized). Averaged by entry month, then tested with a Newey-West t (3 lags), one-sided, direction +. Months with fewer than three events are merged into the next.
Secondary: excess over the small-stock basket; net of cost; 2006-2014 and 2015-2022; 21 and 126-day holds (descriptive).

Survivorship. The panel holds almost only companies still listed in 2026. For events whose ticker has no price, the share is reported. For events from 2020 on, missing prices are requested from DoltHub (post-no-preference/stocks, dates to 2022-12-30 only), giving a sample close to survivor-free. A result that disappears there is rejected.

Promotion: Holm p < 0.05 over all primary tests so far; correct sign in both halves; positive net of cost against matched stocks; positive in the 2020-2022 survivor-checked sample; no single month above 25% of the total.
Nothing after 2022-12-30 is used.
