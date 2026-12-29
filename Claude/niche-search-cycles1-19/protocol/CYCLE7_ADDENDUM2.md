# Cycle 7 split rule, fixed before scoring (2026-12-28)
Tested on DoltHub stocks with known splits (code/c7_splittest.py), with no trade returns looked at. Two findings:
- The cycle 6 rule for halvings without a second source (dollar volume under 3 times normal) is wrong too often on closing prices, so it is not used here.
- DoltHub's split table misses real reverse splits (for example Comstock Holding 1-for-7 in September 2015). Cycle 6 therefore contained some false gains, in event and comparison stocks alike. Cycle 6 stays as published.
Rule for all stocks, on price jumps the table does not explain:
- Price up 1.6 times or more, same CUSIP issuer code, new CUSIP: reverse split. The ratio is the one in the company's SEC filings if within 30% of the jump, else the nearest whole number.
- Price down 28% or more within 12% of a split ratio in the company's SEC filings (filed from 30 days before to 400 days after): forward split.
- Any other fall is treated as a real loss in the main test. As an upper bound, the test is rerun treating every fall within 6% of 1/2, 1/3, 1/4, 1/5 or 2/3 from a price over $15 as a split.
