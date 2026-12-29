# Instructions for Dot: independent audit result, 27 December 2026

Scope: BTC synthetic v1, v2, and Stage 1 E1 to E9 (103 source files hashed, project mounted read-only). Cycle 2 was read; only the Shen "sl" rule was reproduced. Cycles 3 to 6 appeared after 10:51 UTC while this was being written and are **not audited**; note that cycles 4 and 6 use BTCUSDT futures data, which the original protocol excluded, so confirm that scope with the owner. Everything below runs offline. This audit grants no new data, account or trading permission.

## What to do, in order

1. **Fix the quote-age rule everywhere (B1).** Tardis `quotes` rows are written only when the best quote changes. Replace "age <= 1 s" with "last row stands, void after 60 s of silence". Use `engine/fixes/quotes.py`. Remove the `accept_stale` mutant from `btc-explore-cycle2-execution-20261227/mutations.py`: it protects the bug.
2. **Never drop a day or trade because the exit was missed (B2).** Retry until filled and charge the real later price. If the data ends, charge a stated worst case.
3. **Correct the published record** using the table "Status of each result".
4. **Clip features to the training 1st/99th percentile, and always compare a model with a constant forecast (B3).**
5. **Measure information first, tradability second.** For each feature report gross, full-coverage correlation with the later mid move, before any fee hurdle or flag.
6. **Stop intraday taker tests at Kraken starter fees.** They cannot pass (see "Arithmetic").
7. **Run the two tests below.** Test 2 needs the owner's yes first, because its signal comes from a second venue.
8. Adopt `engine/fixes/` only after your own review. Originals are untouched in `engine/orig/`.

## Bugs, ranked

| # | Severity | Where | Smallest case | Expected | Observed | Reached a reported result? |
|---|---|---|---|---|---|---|
| B1 | High | aflow `explore.py:30`; `explore_quote.py:14`; `explore_top_rebuild.py:14`; Binance.US `study.py:47,51`; `timing.py:16`; `sensitivity.py:16`; `replay.py:191` | Best quote unchanged for 1.2 s | Tradable | "Stale", rejected | **Yes: E5, E6, E8, E9, E12.** Kraken trades printed at a quote 1 to 60 s old 100.0% of the time (all ages: 52 misses in 201,458) |
| B2 | High | `explore_obv.py:63,78`; `explore_quote.py:43-49`; Binance.US `study.py:87`; `explore_top_rebuild.py:76,81` | No print in one 10 s window at 23:50 | Exit a little later | Whole day void, or later signals blocked | **Yes: E2, E3, E6 to E9.** The dropped days were losers |
| B3 | High | aflow `explore.py:63,109` | One tiny top-of-book size | Bounded feature | OFI median 2.4, max 1,066 on your rows (73,707 at full coverage). Baseline MSE 344 as coded, 298 clipped, 269.5 for a constant forecast. At full coverage: 312, 201, 207 | **Yes: E5**, together with B1 |
| B4 | High | aflow `explore.py:116-119` | No flags in evaluation | "No evidence either way" | "B+A 0.37% worse" | **Yes: E5.** Deleting the single flagged training row from B gives 345.682 against 345.672 for B+A |
| B5 | High | Binance.US `study.py:81` | One 10-minute bar with no trade | Use the quote mid | Next 24 decisions lost | **Yes: E9.** 59 empty bars erased 434 of 952 decisions |
| B6 | High if used | `synthetic_statistical_gate.py:75-77` | p = (0.001, NaN) or (0.001, -0.5); or one endpoint missing | Error | Approves, adjusted p 0.002 | No caller outside its own tests |
| B7 | High if used | `v2-passive/passive.py:103-104,124` | 5,000 lots sell below our resting bid | We are filled | 0 filled, order vanishes | No. Synthetic: 579 fills instead of 2,730 |
| B8 | Medium | `replay.py:154,259-274` | Ask leaves venue 100 ms before we arrive, we hear 20 ms after | No fill at the old price | 10 lots filled, integrity OK | No. On 210 of 300 random delayed feeds fills were wrong. Real cost after a bullish imbalance: +0.011 bp. The brief's "tie order" bug is one case of this; a tie rule alone does not fix it |
| B9 | Medium | `replay.py:151` | Two messages in one packet | Accept both | Fault, run ungradable for ever | No, but 58% of Kraken and 30% of Binance.US trade rows share a timestamp |
| B10 | Medium | `replay.py:219` | Exit misses, next entry already sent | Hold 10 lots | Holds 20 | No |
| B11 | Medium | `v2-aflow/aflow.py:153` | Complete data, zero trades | Reject | "Ungradable" | Synthetic only |
| B12 | Low | `replay.py:37` | `1.0` or `True` as unit | Error | Accepted, cash becomes float | No |
| B13 | Low | `STAGE1_CYCLE_REPORT.md` E1/E4 | n/a | "1h hold" | Says 2h exit; `analysis.py:95` and `expansion.py:31` hold 1h | Wording only; both holds tested |

Regression tests: `engine/test_fixes.py`. B1 `Quotes`, `test_unchanged_quote_with_live_feed`; B2 `Quotes`, `test_bootstrap_and_bounds`; B3 `test_one_outlier_...`; B5 `Quotes`; B6 `Gate`; B7 `PassiveFixes`; B8 `test_vanished_ask_...`, `test_tie_...`, `test_against_independent_matcher`; B9 `test_two_messages_...`; B10 `test_no_stacked_inventory`; B11 `test_no_trades_on_good_data_...`; B12 `test_integer_units`.

Two of your passive tests now fail on purpose: `test_priority_increases_and_wrong_prints` and `test_price_removed_and_stale` assert the B7 behaviour. `test_train_only_suffix_and_quantiles` needs clipped inputs.

## Status of each result

All of E1 to E9 were reproduced with separate code, and every figure compared matched. The arithmetic is right; some rules and conclusions are not.

| Result | Your verdict | Audit verdict |
|---|---|---|
| E1 quarter-hour | Reject | **Correct.** Kraken mid to mid -0.11 bp (SE 0.21). Bitstamp 2025: +0.085 bp (SE 0.045), 34,368 slots |
| E1, E4 shock reversal | Reject on 2 and 5 trades | **Right answer, too little evidence then.** Bitstamp 2025, 173 trades: 1h -3.9 bp (SE 6.0), 2h -12.1 bp (SE 7.9), before costs |
| E2 price MA, 10 bp/leg | +$28.83 on 10 days | **Artefact.** With the 2 dropped days: -$7.14. Rejection stands |
| E2 OBV, CVD; E3; E7 | Reject | **Correct.** 50 bp band on Bitstamp 2025: -1.4 bp gross per round trip |
| E5 A-FLOW flag | Ungradable | **Now gradable.** Coverage 190 to 1,690 of 1,716. Flag: -0.25 bp (SE 3.0, n=26). No sign of value, still low power |
| E5 baseline | Not examined | **Missed signal.** See below |
| E6 quote costs | 6 common days | Too few days, chosen by coverage. Do not cite the band's +$34.24 |
| E8 stall, rebuild | Reject | **Correct.** Gross -0.33 bp (SE 0.47); with rebuild +0.70 bp (SE 0.56) |
| E9 Binance.US MA | -3.0 bp on 2 days | **Right sign, wrong size.** All 8 days: -48.8 bp/day (trade bars), -43.6 (SE 31) with quote bars at 2 bp |
| E9 Binance.US QH | -0.33 bp | Denominator hides the loss: average deployed was $50 of $1,000, so -6.5 bp of money used |
| Cycle 2 Shen "sl" | (reproduced) | **Undecided.** Full 2025 gross +4.9 bp (SE 2.8, n=161), about equal to the cheapest cost |

The 38,851 excluded Binance.US rows: keeping them restores **0** signals (1 bar of 1,152). Keep tied rows anyway, priced at the worst trade in the packet.

## The signal the pipeline missed

`I = (bid size - ask size) / (bid size + ask size)` from the best quote. It was the fourth feature of the E5 baseline, and on your own 160 scored rows it already had correlation 0.199.

- Kraken 2024, 1-minute grid, 250 ms delay, 5-minute hold: correlation +0.204, positive on 12 of 12 days. Rotated-outcome placebo: SD 0.010, maximum 0.035 in 1,000.
- I >= 0.8: +2.93 bp (SE 0.28). I <= -0.8: -2.90 bp (SE 0.29).
- Long/cash taker, real spread, no fee: +2.54 bp a trade (SE 0.28, n=1,982). It breaks even near 1.3 bp per leg. **Kraken charges 80 bp at the starter tier, so this is not a profit there.**
- Binance.US's own imbalance is far weaker: correlation +0.038, and it earned nothing before fees (-0.82 bp a trade, SE 0.80).
- Resting bids do not rescue it. Mid 5 minutes after a passive fill: -4.1 bp Kraken, -1.3 bp Binance.US.
- Status: found after many looks on data already seen. Exploratory.

## Arithmetic that should gate every new idea

Correlation a signal needs so that its strongest 10% of trades break even (move sizes from your data):

| Hold | Kraken 80 bp/leg (161 bp round trip) | 5 bp round trip |
|---|---|---|
| 5 min | 6.1, impossible | 0.19 |
| 15 min | 3.4, impossible | 0.11 |
| 60 min | 1.5, impossible | 0.05 |
| 4 h | 0.78, unrealistic | 0.02 |

Your 10 bp/leg Kraken case needs $10M of monthly volume or assets. The 2 bp per side concession is far too high for Kraken (median spread about 0.016 bp). The 10%-of-top-size cap allowed a median of about $2 to $200 per order on Binance.US; use `book_snapshot_25` and walk real depth.

## Approval gate

- Use `engine/fixes/gate.py`: exact endpoints, units, coverage, trade count and severe cost, with four outcomes.
- "One unresolved exit voids the study" is unworkable. At 0.01% failures per trade, 8,640 trades void it 58% of the time. Yours failed 10% on Kraken.
- The 90-day block bootstrap approves a break-even strategy 3.7% to 5.6% of the time, not 2.5%. Use a 98.5% bound or more days.
- A-FLOW could pass only with a planted move of 250 to 300 bp in five minutes. The largest 5-minute move in your 12 days was 147 bp.

## Next tests: freeze, hash and commit to Git before downloading

**Test 1, is the signal real?** 24 unseen days: Kraken `quotes`, first of each month, January 2025 to December 2026 (free, no key). Definition exactly as above, no fitting. Pass: mean daily correlation at least 0.10 and positive on at least 20 of 24 days. Otherwise drop it.

**Test 2, can it pay anywhere? Owner approval needed.** Does Kraken's imbalance, or a Kraken minus Binance.US price gap, predict the Binance.US BTC/USD mid over 1, 5 and 15 minutes? Orders only on Binance.US.
- Develop on the 8 dates you have (May to December 2026), adding Kraken quotes for those dates.
- Confirm once on January 2025 to April 2026, both venues, with `book_snapshot_25` depth.
- Costs: 2.5 bp per leg (from 15 January 2027), real spread, real depth.
- Pass: at least 200 trades and a day-clustered 97.5% lower bound above zero net. Stop if the strongest 10% of signals move Binance.US less than two fees plus the spread.

**Test 3, longer holds.** On Bitstamp 2025 (already on disk) allow only ideas holding 1 hour or more, and count every variant.

Tardis CSV files omit disconnects. Get them from its raw replay API, free for the same first-of-month days, to replace the 60-second guess.

## Housekeeping

- "Frozen" protocols are supported only by file times, which agree with your account but can be edited. Commit each one to Git first.
- Say "inconclusive" for small samples in both directions. Two winning trades were "inconclusive"; five losing ones were "reject".
- Unchanged at the end: 103 hashed sources, and size and date of all 5,474 original files. No database, SPY, holdout or quarantined file was opened.
