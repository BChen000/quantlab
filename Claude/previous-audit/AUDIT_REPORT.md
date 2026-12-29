# QuantLab Bitcoin audit

Dec 27, 2026 · @the owner

No strategy tested so far makes money after fees, and Dot was right to reject all of them. But its data rules threw away most of the usable data and hid one real predictive signal. That signal is too small to pay Kraken’s fees, so it is a lead, not a profit.

## Verdicts

| Part | Verdict | Why |
| --- | --- | --- |
| Arithmetic and accounting | Sound | Separate code matched every figure compared across E1 to E9, to the cent |
| Data handling | Broken | A 1-second rule treats a calm market as missing data |
| Trade simulator | Not ready | It filled orders wrongly on 210 of 300 test feeds; no reported result used it |
| Approval gate | Unsafe | It approves invalid inputs, and one stuck trade voids a 90-day study |
| Evidence of profit | None | Nothing clears realistic fees |

## The signal Dot missed

When Kraken’s best bid shows much more size than its best ask, the price tends to rise over the next five minutes, and the reverse. The measure is (bid size − ask size) / (bid size + ask size).

- **Strength:** correlation of 0.20 with the next five-minute move, positive on 12 of 12 days in 2024. Scrambled outcomes never got above 0.035 in 1,000 tries.
- **Size:** about 2.9 bp (0.029%) per five minutes when the measure is 0.8 or higher.
- **Cost:** it breaks even at about 1.3 bp per trade side. Kraken’s starter fee is [80 bp per side](https://www.kraken.com/pro/fees).
- **On Binance.US:** that venue’s own version is about five times weaker and earned nothing even before fees (−0.8 ± 0.8 bp a trade).

This was already an input to Dot’s A-FLOW model, but the report only compared two versions of that model with each other. I found it after many checks on data already seen, so it needs a test on fresh days.

## Your seven questions

1. **Math or coding mistakes?** The profit arithmetic is right. The mistakes are in data rules, one badly scaled model input, and simulator code no real result used yet.
2. **Execution too strict or too generous?** Both. Too strict: the 1-second quote rule, one-shot exits, and a size cap that allowed a median of $2 to $200 per order on Binance.US. Too generous: days with stuck positions were dropped, and those days were losers.
3. **Are exclusions destroying signals?** Yes, but not the ones you suspected. Restoring the 38,851 Binance.US rows brings back **zero** signals. The real cause was 59 ten-minute windows with no trades, which erased 434 of 952 decisions. For A-FLOW, fixing the rules raises usable slots from 190 to 1,690 of 1,716.
4. **Rejected correctly?** Yes, every one. Shock reversal was rejected on too few trades, but now fails on 173.
5. **Costs and denominators?** The fee formula is right. The Binance.US quarter-hour loss of 0.33 bp is per $1,000 requested, but only about $50 was used. Per dollar used, it lost 6.5 bp.
6. **Is the method too restrictive?** Yes. It asks “does this beat fees?” before “does this predict anything?”, so real signals never get seen.
7. **Better data or methods?** Yes, and free. Tardis offers [every data type for the first day of each month](https://docs.tardis.dev/faq/billing-and-subscriptions), including full order-book depth.

## Problems, most important first

| Problem | Effect | Fix |
| --- | --- | --- |
| Quotes older than 1 second are discarded | Tardis writes a quote row [only when the best price or size changes](https://docs.tardis.dev/downloadable-csv-files/data-types), so “old” means unchanged. Kraken trades matched these quotes 100.0% of the time | Keep the last quote; void it only after 60 seconds of silence |
| Days with a stuck exit are dropped | Moving average at 10 bp per side on Kraken: reported +$28.83, actually −$7.14. On Binance.US: reported −3.0 bp a day, actually about −49 | Keep trying to exit and charge the real later price |
| No comparison with a constant guess | A-FLOW’s model scored worse than guessing the average, and nobody noticed | Always include a constant forecast; limit extreme inputs |
| A-FLOW called “0.37% worse” | The signal never fired in the test period; the gap comes from one training row | Report “no evidence either way” |
| Gate accepts invalid or missing inputs | Could approve a bad strategy. It has not been used on real results | Strict replacement, included |
| Resting orders vanish when the price falls through them | Finds 579 fills where 2,730 should happen | Fixed copy, included |
| Orders match the price we last heard, not the exchange’s | Real effect so far is tiny: 0.011 bp | Fixed copy, included |

The brief’s four findings are all real, but none touched a reported result. Its tie-order bug is one case of the last row above, so its suggested fix would not be enough.

## The rejected strategies, retested

Results are before fees, after fixing the data rules. ± is one standard error.

| Strategy | Retest | Verdict |
| --- | --- | --- |
| Quarter-hour buying | +0.09 ± 0.05 bp over 34,368 slots (Bitstamp 2025) | Rejected |
| Shock reversal, 1-hour hold | −3.9 ± 6.0 bp over 173 trades (Bitstamp 2025) | Rejected |
| Moving average with 0.5% band | −1.4 bp per round trip (Bitstamp 2025) | Rejected |
| A-FLOW flag | −0.3 ± 3.0 bp over 26 signals (Kraken 2024) | No sign of value; still a small sample |
| Bid rebuilding | +0.7 ± 0.6 bp over 173 signals (Kraken 2024) | Rejected |
| Late-day reversal (cycle 2) | +4.9 ± 2.8 bp over 161 trades (Bitstamp 2025) | Undecided; about equal to the cheapest fees |

Resting a bid to avoid taker fees does not help either. Five minutes after a fill, the price was 4.1 bp lower on Kraken and 1.3 bp lower on Binance.US.

## What to do next

Stop testing short trades at Kraken’s starter fees. A round trip costs about 161 bp, while a typical one-hour move in the 2024 data is about 63 bp. No realistic forecast of trades that short can close that gap.

1. **Send Dot the instructions file.** It contains the bug list, corrected results, fixes and tests.
2. **Confirm the signal** on 24 fresh Kraken days, January 2025 to December 2026, with the rule fixed in advance.
3. **Test whether it can pay:** does Kraken’s imbalance predict Binance.US prices, where trading is far cheaper? Fees there are [0% maker and 0.02% taker](https://www.binance.us/fees) now, rising to [0.015% and 0.025%](https://support.binance.us/en/articles/19013181-updates-to-advanced-spot-trading-fees-effective-january-15-2027) on January 15, 2027.
4. **Otherwise, hold longer.** At one hour or more, a weak forecast can cover a 5 bp round trip.

### Decisions that are yours

- [ ] Allow a signal from one exchange to drive trades on another? Step 3 needs this, and the project currently says single venue.
- [ ] Are Bitcoin futures data allowed as inputs? Dot has started using them in cycles 4 and 6, though the original protocol excluded them.

## Limits and safeguards

- **Not audited:** cycles 3 to 6, which Dot added while this was being written. In cycle 2, only the late-day reversal was reproduced.
- **Sample:** the Kraken and Binance.US data cover only the first day of each month. All of it has now been seen, so nothing here confirms an edge.
- **Fixes:** they pass 20 new tests, including agreement with a separate simulator on 300 random feeds. They are not installed; Dot should review them first.
- **Preserved:** all 5,474 original files kept the same size and date. No database, SPY result, holdout or quarantined file was opened, and all raw data files stayed on the Mac. A few individual prices did appear in my working output while I checked results; none are in the report or the package.
- **Authorization:** the only record on disk of your Stage 1 permission was Dot’s summary, but your message to me confirms it.

Fee and data facts come from the linked pages, retrieved December 26–27, 2026. This is research analysis, not financial advice.
