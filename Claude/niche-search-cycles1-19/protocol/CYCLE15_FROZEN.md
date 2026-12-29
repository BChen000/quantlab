# Cycle 15 frozen protocol, 2026-12-28, written before any return below was computed
the owner asked to look at egg prices again. Dot's frozen CALM rule (E1) is not touched, changed or re-scored. HOLDOUT_EXPOSURE.md says Claude should not design a new CALM rule after seeing pieces of 2023-2026 CALM news. To limit that, one formula is used for every product and nothing is chosen for eggs in particular. Data stops at 2022-12.

## Signal, the same for every product
Producer price index (BLS, through FRED). Price push = (log price now - 3 months ago) - (the same 3-month change one year earlier). The second part removes the season. The figure for a month is used from the last trading day of the next month, about two weeks after BLS publishes it. FRED shows final figures; BLS revises for four months, so there is a small look-ahead.

## Test 61: eggs and Cal-Maine, 2003 to 2022
Eggs for fresh use (WPU017107). Own CALM when the price push is above zero, short when below. Measured on CALM's return minus its 126-day beta times a small-stock basket. After 0.15% per side when the position flips. p: larger of Newey-West and all circular shifts of the signal by 12 months or more.
Shown: long-only, 2003-2011 and 2012-2022, reaction in the same month as the price move, and the smallest edge this test can see.

## Test 62: the same idea for every small producer, 2012-07 to 2022
Companies: goods producers and others whose SIC code maps to a BLS industry price through the Census SIC to NAICS table. Finance (6000-6999) and drug makers (2833-2836) are out because no price series describes them. SIC 0200 (livestock, mostly Cal-Maine) uses the egg index, SIC 0100 uses farm products (WPU01).
Same engine as cycle 13 with the industry control removed, since the signal is about industries. Every month rank the mapped companies by their industry's price push, hold the top fifth, sell when out of the top 40%. Result: return over similar stocks, minus the average mapped company. Same costs. Fake signals: price series shuffled between industries, 200 times.
Shown: bottom fifth, both halves, one month faster and one month slower.
Both are main tests. Count: 62.
