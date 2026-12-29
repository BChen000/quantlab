# Price fix for cycles 7 to 11, written before any rerun (2026-12-28)
Found while checking test 46: after a stock stops trading, the SEC fails file can repeat one stale price for weeks (Einstein Noah: bought out at 20.25, file shows 16.68). Cycles 7 to 9 and 11 could use it as an exit price.
- Fix: after a stock's last listed day, later SEC prices are ignored if the first 12 have two or fewer different values, or one value makes up 70% of them. Real over-the-counter trading, where prices move, is kept.
- 1,366 of 3,671 endings had stale prices. 13% of those were off by more than 5%, some up, some down.
- Every main test that used these prices is rerun with nothing else changed: 31 to 44 and 46. These are corrections, not new tests. The earlier figures are kept in results/before_price_fix/.
- Test 46: SuperValu (January 2013) was an offer for up to 30% of the shares and is dropped under the frozen rule. It was the biggest winner. The filter now reads "up to N%".
- Test 46 exit is the last price on or before the last listed day.
