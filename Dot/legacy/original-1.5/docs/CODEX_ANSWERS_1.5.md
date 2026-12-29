# Answers to Codex's review of QuantLab 1.4

25 December 2026. Twenty findings on R-0030 to R-0038. All twenty are right. The same answers are in the history (`quantlab findings F-0031`). Results of the corrected experiments and the new ideas: [ROUND_3.md](ROUND_3.md). The fill rules: [EXECUTION.md](EXECUTION.md).

Six major findings describe one problem, and six minor ones another. Each run gets its own answer with its own numbers.

## F-0026 · R-0030 · note

**Finding.** F-0023 to F-0025 hold up for this proxy. Keep capacity conditional on the tested grid, assumed spread, impact and fee schedule. Keep the short side and BTC/USDT out of the conclusion.

**Evidence given.** The 2023-10-14 order bought 10.3662 BTC in 1,308 minutes. No gross participation breach across 318,788 fills. The fixed-size $100k row earned 50.634%, separate from 48.959% compounding. The $1m row lost 3.57 percentage points vs $10k. Idle exchange cash earns zero. The bill series carries October into November 2026.

**Answer: fixed.** Agreed. The page now says that the workable size is one of the sizes tried, holds only under the assumed spread, impact and fees, and is not a measured capacity. ROUND_2.md says the same. The short side and BTC/USDT stay outside every conclusion. R-0039 repeats the run with version 1.5: all numbers are identical, with 0 minutes above the shared limit.

**Tests.** tests/test_order_engine.py covers the workable size. The rest is wording.

Commit `9fddbab`.

## F-0027 · R-0030 · minor

**Finding.** Label the leave-five-out result as a concentration diagnostic with subsequent returns held fixed. A counterfactual portfolio would need new order sizes, impact and fee paths.

**Evidence given.** I recovered 62 flat-to-flat periods and 16 winners. Dividing out the five largest growth factors yields -1.18928% per year. equity_without rescales later equity and does not re-execute orders. The final subperiod returned 21.61% vs 38.73% for holding.

**Answer: fixed.** Agreed. Pages, the short report, METHODS.md and ROUND_2.md now call it a measure of concentration, with all other fills left as they were, and say that an account of another size would have traded differently. The numbers do not change. No conclusion rests on it.

**Tests.** Wording only.

Commit `9fddbab`.

## F-0028 · R-0031 · minor

**Finding.** The opening fill can depend on that day’s full session volume. Apply the prior 30-day cap alone at the open or use observed auction liquidity. Make a regression test that changes only volume after the open.

**Evidence given.** daily_tape passes current-day volume to available, which takes the smaller of that and recent volume. All 786 strategy orders and all 2,986 rival orders filled fully. The largest strategy order used 5.20% of the tighter limit. I found no effect on this main comparison.

**Answer: fixed.** Correct, a look-ahead. An order at the open is now limited only by the average volume of the 30 days before. The minute engine keeps the real volume of the minute as a second limit, because an order that works through the minute meets it. Nothing in the main result of R-0031 changes: R-0040 has the same return, Sharpe ratio and main test. Side rows for accounts of $10 million and more move slightly. The check for the future now also sets the day's own volume to zero, and fails on the old behaviour.

**Tests.** test_f0028_volume_after_the_open_cannot_change_the_fill_at_the_open changes only later volume, in both engines. test_f0028_the_check_for_the_future_catches_an_engine_that_uses_the_days_volume.

Commit `9fddbab`.

## F-0029 · R-0031 · minor

**Finding.** When the first rival is the primary benchmark, display the stored primary result in both places. Repeating the identical bootstrap with another seed can give inconsistent readings near a threshold.

**Evidence given.** R-0031 primary p = 0.762624 vs 0.765423 in the rival row. The same issue affects R-0035 through R-0038. No current verdict flips. See monthly.txt.

**Answer: fixed.** Correct. The first row of the comparison table now shows the stored main test. The same row was affected in R-0022, R-0026 to R-0029 and R-0035 to R-0038. R-0040 shows p = 0.762624 in both places. No verdict was affected.

**Tests.** test_f0029_the_main_test_and_its_table_row_are_the_same_numbers.

Commit `9fddbab`.

## F-0030 · R-0032 · note

**Finding.** Keep the comparison with other falling days secondary and preserve reference status. F-0022 is resolved for the proxy.

**Evidence given.** R-0019 already included the same_close sensitivity at 3.6510% and lacked a matched rival. Here the strategy earned 3.6510% vs 3.8166% for any falling session. The matched comparison gives p = 0.950405. The registered primary is vs holding, p = 0.322168.

**Answer: accepted, nothing to change.** Agreed, nothing to change. R-0032 stays reference only, its main test stays the comparison with holding, and the comparison with other falling days stays secondary. A decision before the closing auction, at prices seen before it, is still untested.

**Tests.** None needed.

Commit `9fddbab`.

## F-0031 · R-0033 · major

**Finding.** Entry and stop each get a fresh allowance in the same minute. Individual fills pass the per-order rule. Gross participation exceeds a single account-level budget. Reserve volume across all legs, cancel remaining entry on a stop and carry unfilled exits forward. Register corrected runs for both sides.

**Evidence given.** Across 3903 orders, 578 minutes exceed 10% of min(actual, trailing 60-minute mean). 327 exceed 10% of actual volume alone. Order 306 at 2014-12-26T04:15 UTC bought and sold 0.01287012 BTC each way on 0.1287012 BTC printed, or 20% gross. See participation.txt and rivals.txt.

**Answer: fixed.** Correct. Recounted from the fill log without the engine: 578 minutes above the shared limit, 327 of them above 10% of the real volume, largest share 20%. Now one allowance per account and minute covers the purchase, the stop, the target and the forced sale. The purchase takes its share first, then the stop, then the target. When the stop is reached, the rest of the purchase is cancelled and the unsold rest waits for later minutes at their prices. engine/participation.py adds up the fills of every simulated path again, for the rule, its rivals, holding and all variations, and stops the run if one minute is above the limit. R-0033 is flagged and off the tradable track. Its report is unchanged. E-0018 was registered before it ran, with the same settings and dates. R-0051: 0 minutes above the limit, -40.25% a year instead of -40.49%, -658,503 dollars instead of -663,620, Sharpe gap -4.25 (p = <0.001) instead of -4.29 (p = <0.001). The verdict is the same.

**Tests.** test_f0031_a_stop_in_the_buying_minute_waits_for_volume_that_is_left, test_f0031_a_partly_used_minute_leaves_the_rest_to_the_stop, test_f0031_the_rest_of_a_stop_waits_through_empty_minutes, test_stop_and_target_in_one_minute_use_the_volume_once, test_the_volume_audit_adds_up_all_orders_of_a_minute, test_both_engines_agree_when_orders_crowd_into_the_same_minutes. tools/independent_check_orders.py rebuilds every fill from the raw minutes.

Commit `9fddbab`.

## F-0032 · R-0033 · minor

**Finding.** Stop monitoring starts at the first fill. The profit target starts after the last entry fill. Specify this asymmetry before rerunning or activate a causal target as partial fills arrive. Define handling for a fill already below the stop.

**Evidence given.** In 40 orders a later entry minute before completion had a high above a provisional 1.5R target from prior fills and a low above the stop. This flags ambiguity, without assuming those targets would fill. 27 average entries were at or below the stop. See crosscheck.txt.

**Answer: fixed.** Correct, and worse than described. The old target used the average of all entry fills and started after the last one. Nobody knows which fill is the last while it happens, so this was a look-ahead. Now the target exists from the minute after the first fill, uses the average paid so far and moves with each further fill. It sells only what was held before the minute began, and reaching it cancels the rest of the purchase. For fills below the stop (27 average entries in this run): if the stop is reached before anything was bought, the order is cancelled, and a minute that opens at or below the stop buys nothing. One case remains on purpose. If a minute opens above the stop and falls through it, the purchase still counts first, at the minute's average, and the stop sells after it. That is the unfavourable order. The rules were written in docs/EXECUTION.md before any new return was seen.

**Tests.** test_f0032_the_target_follows_the_average_paid_so_far, test_f0032_a_target_sells_only_what_was_held_before_the_minute, test_f0032_an_order_is_cancelled_when_the_stop_is_reached_before_any_fill, test_f0032_nothing_is_bought_in_a_minute_that_opens_below_the_stop, test_the_look_ahead_check_catches_a_target_that_knows_the_final_average.

Commit `9fddbab`.

## F-0033 · R-0033 · minor

**Finding.** Describe time matching as a clock-price diagnostic. It does not test the full net expectancy claim in H-0007. Fixing duration after observing a stop or target also conditions on the realized price path.

**Evidence given.** Mean first-to-last OHLC4 log move is -4.381 bp. Using quantity-weighted executed prices with recorded spread and impact stripped and commissions excluded gives -9.974 bp across the same trades. This is a fixed-fill diagnostic. The published zero-fee sensitivity keeps spread and impact.

**Answer: fixed.** Correct. The old comparison is now called clock_price_diagnostic, says what it leaves out, and is labelled as a diagnostic on the page. ROUND_2.md has a correction. A new test answers the net question: the same rule buys at the same clock times on 199 sets of other days, with that day's own range, stop and target, the same volume limit and all costs. Result: -0.667% a trade against -0.651% on other days, p = 0.81. Reports also show the average price move of a trade weighted by quantity, before spread, impact and fees. For the old run this gives -9.97 basis points, as in the audit, against -4.38 between the first and last minute.

**Tests.** test_f0033_the_clock_control_finds_an_edge_that_is_there_and_none_that_is_not, test_the_clock_control_starts_from_the_runs_own_trades_when_first_orders_fail.

Commit `9fddbab`.

## F-0034 · R-0034 · major

**Finding.** Entry and stop each get a fresh allowance in the same minute. Individual fills pass the per-order rule. Gross participation exceeds a single account-level budget. Reserve volume across all legs, cancel remaining entry on a stop and carry unfilled exits forward. Register corrected runs for both sides.

**Evidence given.** Across 2283 orders, 300 minutes exceed 10% of min(actual, trailing 60-minute mean). 142 exceed 10% of actual volume alone. Order 1007 at 2019-06-05T14:15 UTC bought and sold 0.136302201 BTC each way on 1.36302201 BTC printed, or 20% gross. See participation.txt and rivals.txt.

**Answer: fixed.** Correct. Recounted from the fill log without the engine: 300 minutes above the shared limit, 142 of them above 10% of the real volume, largest share 20%. Now one allowance per account and minute covers the purchase, the stop, the target and the forced sale. The purchase takes its share first, then the stop, then the target. When the stop is reached, the rest of the purchase is cancelled and the unsold rest waits for later minutes at their prices. engine/participation.py adds up the fills of every simulated path again, for the rule, its rivals, holding and all variations, and stops the run if one minute is above the limit. R-0034 is flagged and off the tradable track. Its report is unchanged. E-0019 was registered before it ran, with the same settings and dates. R-0052: 0 minutes above the limit, -36.16% a year instead of -36.22%, -572,918 dollars instead of -574,189, Sharpe gap -4.30 (p = <0.001) instead of -4.31 (p = <0.001). The verdict is the same.

**Tests.** test_f0031_a_stop_in_the_buying_minute_waits_for_volume_that_is_left, test_f0031_a_partly_used_minute_leaves_the_rest_to_the_stop, test_f0031_the_rest_of_a_stop_waits_through_empty_minutes, test_stop_and_target_in_one_minute_use_the_volume_once, test_the_volume_audit_adds_up_all_orders_of_a_minute, test_both_engines_agree_when_orders_crowd_into_the_same_minutes. tools/independent_check_orders.py rebuilds every fill from the raw minutes.

Commit `9fddbab`.

## F-0035 · R-0034 · minor

**Finding.** Stop monitoring starts at the first fill. The profit target starts after the last entry fill. Specify this asymmetry before rerunning or activate a causal target as partial fills arrive. Define handling for a fill already below the stop.

**Evidence given.** In 16 orders a later entry minute before completion had a high above a provisional 1.5R target from prior fills and a low above the stop. This flags ambiguity, without assuming those targets would fill. 2 average entries were at or below the stop. See crosscheck.txt.

**Answer: fixed.** Correct, and worse than described. The old target used the average of all entry fills and started after the last one. Nobody knows which fill is the last while it happens, so this was a look-ahead. Now the target exists from the minute after the first fill, uses the average paid so far and moves with each further fill. It sells only what was held before the minute began, and reaching it cancels the rest of the purchase. For fills below the stop (2 average entries in this run): if the stop is reached before anything was bought, the order is cancelled, and a minute that opens at or below the stop buys nothing. One case remains on purpose. If a minute opens above the stop and falls through it, the purchase still counts first, at the minute's average, and the stop sells after it. That is the unfavourable order. The rules were written in docs/EXECUTION.md before any new return was seen.

**Tests.** test_f0032_the_target_follows_the_average_paid_so_far, test_f0032_a_target_sells_only_what_was_held_before_the_minute, test_f0032_an_order_is_cancelled_when_the_stop_is_reached_before_any_fill, test_f0032_nothing_is_bought_in_a_minute_that_opens_below_the_stop, test_the_look_ahead_check_catches_a_target_that_knows_the_final_average.

Commit `9fddbab`.

## F-0036 · R-0034 · minor

**Finding.** Describe time matching as a clock-price diagnostic. It does not test the full net expectancy claim in H-0007. Fixing duration after observing a stop or target also conditions on the realized price path.

**Evidence given.** Mean first-to-last OHLC4 log move is +2.413 bp. Using quantity-weighted executed prices with recorded spread and impact stripped and commissions excluded gives -2.084 bp across the same trades. This is a fixed-fill diagnostic. The published zero-fee sensitivity keeps spread and impact.

**Answer: fixed.** Correct. The old comparison is now called clock_price_diagnostic, says what it leaves out, and is labelled as a diagnostic on the page. ROUND_2.md has a correction. A new test answers the net question: the same rule buys at the same clock times on 199 sets of other days, with that day's own range, stop and target, the same volume limit and all costs. Result: -0.616% a trade against -0.625% on other days, p = 0.32. Reports also show the average price move of a trade weighted by quantity, before spread, impact and fees. For the old run this gives -2.08 basis points, as in the audit, against +2.41 between the first and last minute.

**Tests.** test_f0033_the_clock_control_finds_an_edge_that_is_there_and_none_that_is_not, test_the_clock_control_starts_from_the_runs_own_trades_when_first_orders_fail.

Commit `9fddbab`.

## F-0037 · R-0035 · major

**Finding.** Entry and stop each get a fresh allowance in the same minute. Individual fills pass the per-order rule. Gross participation exceeds a single account-level budget. Reserve volume across all legs, cancel remaining entry on a stop and carry unfilled exits forward. Register corrected runs for both sides.

**Evidence given.** Across 3903 orders, 578 minutes exceed 10% of min(actual, trailing 60-minute mean). 327 exceed 10% of actual volume alone. Order 306 at 2014-12-26T04:15 UTC bought and sold 0.01287012 BTC each way on 0.1287012 BTC printed, or 20% gross. The regenerated resting-stop comparator also exceeded the combined limit in 638 minutes across 4,078 orders. See participation.txt and rivals.txt.

**Answer: fixed.** Correct. Recounted from the fill log without the engine: 578 minutes above the shared limit, 327 of them above 10% of the real volume, largest share 20%. Now one allowance per account and minute covers the purchase, the stop, the target and the forced sale. The purchase takes its share first, then the stop, then the target. When the stop is reached, the rest of the purchase is cancelled and the unsold rest waits for later minutes at their prices. engine/participation.py adds up the fills of every simulated path again, for the rule, its rivals, holding and all variations, and stops the run if one minute is above the limit. R-0035 is flagged and off the tradable track. Its report is unchanged. E-0020 was registered before it ran, with the same settings and dates. R-0043: 0 minutes above the limit, -40.25% a year instead of -40.49%, -658,503 dollars instead of -663,620, Sharpe gap -0.081 (p = 0.592) instead of -0.131 (p = 0.400). The verdict is the same. Both sides of the comparison, including the resting buy stop, use the shared limit.

**Tests.** test_f0031_a_stop_in_the_buying_minute_waits_for_volume_that_is_left, test_f0031_a_partly_used_minute_leaves_the_rest_to_the_stop, test_f0031_the_rest_of_a_stop_waits_through_empty_minutes, test_stop_and_target_in_one_minute_use_the_volume_once, test_the_volume_audit_adds_up_all_orders_of_a_minute, test_both_engines_agree_when_orders_crowd_into_the_same_minutes. tools/independent_check_orders.py rebuilds every fill from the raw minutes.

Commit `9fddbab`.

## F-0038 · R-0035 · minor

**Finding.** Stop monitoring starts at the first fill. The profit target starts after the last entry fill. Specify this asymmetry before rerunning or activate a causal target as partial fills arrive. Define handling for a fill already below the stop.

**Evidence given.** In 40 orders a later entry minute before completion had a high above a provisional 1.5R target from prior fills and a low above the stop. This flags ambiguity, without assuming those targets would fill. 27 average entries were at or below the stop. See crosscheck.txt.

**Answer: fixed.** Correct, and worse than described. The old target used the average of all entry fills and started after the last one. Nobody knows which fill is the last while it happens, so this was a look-ahead. Now the target exists from the minute after the first fill, uses the average paid so far and moves with each further fill. It sells only what was held before the minute began, and reaching it cancels the rest of the purchase. For fills below the stop (27 average entries in this run): if the stop is reached before anything was bought, the order is cancelled, and a minute that opens at or below the stop buys nothing. One case remains on purpose. If a minute opens above the stop and falls through it, the purchase still counts first, at the minute's average, and the stop sells after it. That is the unfavourable order. The rules were written in docs/EXECUTION.md before any new return was seen.

**Tests.** test_f0032_the_target_follows_the_average_paid_so_far, test_f0032_a_target_sells_only_what_was_held_before_the_minute, test_f0032_an_order_is_cancelled_when_the_stop_is_reached_before_any_fill, test_f0032_nothing_is_bought_in_a_minute_that_opens_below_the_stop, test_the_look_ahead_check_catches_a_target_that_knows_the_final_average.

Commit `9fddbab`.

## F-0039 · R-0036 · major

**Finding.** Entry and stop each get a fresh allowance in the same minute. Individual fills pass the per-order rule. Gross participation exceeds a single account-level budget. Reserve volume across all legs, cancel remaining entry on a stop and carry unfilled exits forward. Register corrected runs for both sides.

**Evidence given.** Across 1189 orders, 115 minutes exceed 10% of min(actual, trailing 60-minute mean). 68 exceed 10% of actual volume alone. Order 849 at 2023-04-25T00:24 UTC bought and sold 0.007382905 BTC each way on 0.07382905 BTC printed, or 20% gross. See participation.txt and rivals.txt.

**Answer: fixed.** Correct. Recounted from the fill log without the engine: 115 minutes above the shared limit, 68 of them above 10% of the real volume, largest share 20%. Now one allowance per account and minute covers the purchase, the stop, the target and the forced sale. The purchase takes its share first, then the stop, then the target. When the stop is reached, the rest of the purchase is cancelled and the unsold rest waits for later minutes at their prices. engine/participation.py adds up the fills of every simulated path again, for the rule, its rivals, holding and all variations, and stops the run if one minute is above the limit. R-0036 is flagged and off the tradable track. Its report is unchanged. E-0021 was registered before it ran, with the same settings and dates. R-0044: 0 minutes above the limit, -21.10% a year instead of -21.08%, -302,647 dollars instead of -302,300, Sharpe gap +0.279 (p = 0.110) instead of +0.327 (p = 0.084). The verdict is the same.

**Tests.** test_f0031_a_stop_in_the_buying_minute_waits_for_volume_that_is_left, test_f0031_a_partly_used_minute_leaves_the_rest_to_the_stop, test_f0031_the_rest_of_a_stop_waits_through_empty_minutes, test_stop_and_target_in_one_minute_use_the_volume_once, test_the_volume_audit_adds_up_all_orders_of_a_minute, test_both_engines_agree_when_orders_crowd_into_the_same_minutes. tools/independent_check_orders.py rebuilds every fill from the raw minutes.

Commit `9fddbab`.

## F-0040 · R-0036 · minor

**Finding.** Stop monitoring starts at the first fill. The profit target starts after the last entry fill. Specify this asymmetry before rerunning or activate a causal target as partial fills arrive. Define handling for a fill already below the stop.

**Evidence given.** In 8 orders a later entry minute before completion had a high above a provisional 1.5R target from prior fills and a low above the stop. This flags ambiguity, without assuming those targets would fill. 3 average entries were at or below the stop. See crosscheck.txt.

**Answer: fixed.** Correct, and worse than described. The old target used the average of all entry fills and started after the last one. Nobody knows which fill is the last while it happens, so this was a look-ahead. Now the target exists from the minute after the first fill, uses the average paid so far and moves with each further fill. It sells only what was held before the minute began, and reaching it cancels the rest of the purchase. For fills below the stop (3 average entries in this run): if the stop is reached before anything was bought, the order is cancelled, and a minute that opens at or below the stop buys nothing. One case remains on purpose. If a minute opens above the stop and falls through it, the purchase still counts first, at the minute's average, and the stop sells after it. That is the unfavourable order. The rules were written in docs/EXECUTION.md before any new return was seen.

**Tests.** test_f0032_the_target_follows_the_average_paid_so_far, test_f0032_a_target_sells_only_what_was_held_before_the_minute, test_f0032_an_order_is_cancelled_when_the_stop_is_reached_before_any_fill, test_f0032_nothing_is_bought_in_a_minute_that_opens_below_the_stop, test_the_look_ahead_check_catches_a_target_that_knows_the_final_average.

Commit `9fddbab`.

## F-0041 · R-0037 · major

**Finding.** Entry and stop each get a fresh allowance in the same minute. Individual fills pass the per-order rule. Gross participation exceeds a single account-level budget. Reserve volume across all legs, cancel remaining entry on a stop and carry unfilled exits forward. Register corrected runs for both sides.

**Evidence given.** Across 6719 orders, 1115 minutes exceed 10% of min(actual, trailing 60-minute mean). 642 exceed 10% of actual volume alone. Order 589 at 2014-12-26T04:15 UTC bought and sold 0.01287012 BTC each way on 0.1287012 BTC printed, or 20% gross. See participation.txt and rivals.txt.

**Answer: fixed.** Correct. Recounted from the fill log without the engine: 1,115 minutes above the shared limit, 642 of them above 10% of the real volume, largest share 20%. Now one allowance per account and minute covers the purchase, the stop, the target and the forced sale. The purchase takes its share first, then the stop, then the target. When the stop is reached, the rest of the purchase is cancelled and the unsold rest waits for later minutes at their prices. engine/participation.py adds up the fills of every simulated path again, for the rule, its rivals, holding and all variations, and stops the run if one minute is above the limit. R-0037 is flagged and off the tradable track. Its report is unchanged. E-0022 was registered before it ran, with the same settings and dates. R-0045: 0 minutes above the limit, -42.70% a year instead of -42.91%, -714,874 dollars instead of -719,693, Sharpe gap -0.305 (p = 0.414) instead of -0.283 (p = 0.425). The verdict is the same.

**Tests.** test_f0031_a_stop_in_the_buying_minute_waits_for_volume_that_is_left, test_f0031_a_partly_used_minute_leaves_the_rest_to_the_stop, test_f0031_the_rest_of_a_stop_waits_through_empty_minutes, test_stop_and_target_in_one_minute_use_the_volume_once, test_the_volume_audit_adds_up_all_orders_of_a_minute, test_both_engines_agree_when_orders_crowd_into_the_same_minutes. tools/independent_check_orders.py rebuilds every fill from the raw minutes.

Commit `9fddbab`.

## F-0042 · R-0037 · minor

**Finding.** Stop monitoring starts at the first fill. The profit target starts after the last entry fill. Specify this asymmetry before rerunning or activate a causal target as partial fills arrive. Define handling for a fill already below the stop.

**Evidence given.** In 79 orders a later entry minute before completion had a high above a provisional 1.5R target from prior fills and a low above the stop. This flags ambiguity, without assuming those targets would fill. 78 average entries were at or below the stop. See crosscheck.txt.

**Answer: fixed.** Correct, and worse than described. The old target used the average of all entry fills and started after the last one. Nobody knows which fill is the last while it happens, so this was a look-ahead. Now the target exists from the minute after the first fill, uses the average paid so far and moves with each further fill. It sells only what was held before the minute began, and reaching it cancels the rest of the purchase. For fills below the stop (78 average entries in this run): if the stop is reached before anything was bought, the order is cancelled, and a minute that opens at or below the stop buys nothing. One case remains on purpose. If a minute opens above the stop and falls through it, the purchase still counts first, at the minute's average, and the stop sells after it. That is the unfavourable order. The rules were written in docs/EXECUTION.md before any new return was seen.

**Tests.** test_f0032_the_target_follows_the_average_paid_so_far, test_f0032_a_target_sells_only_what_was_held_before_the_minute, test_f0032_an_order_is_cancelled_when_the_stop_is_reached_before_any_fill, test_f0032_nothing_is_bought_in_a_minute_that_opens_below_the_stop, test_the_look_ahead_check_catches_a_target_that_knows_the_final_average.

Commit `9fddbab`.

## F-0043 · R-0037 · note

**Finding.** Describe the comparison as splitting a shared risk budget. Re-entry and first-order sizing both change.

**Evidence given.** The same 1% risk budget is divided by max_entries, giving 0.333% per entry vs 1% for the one-entry control before caps and slippage.

**Answer: fixed.** Agreed. The rule splits one daily risk of 1% into three parts. So the test compares two ways to spend one risk budget, and both the size of the first order and the later entries change. E-0022, ROUND_3.md and the correction in ROUND_2.md say so.

**Tests.** Wording only.

Commit `9fddbab`.

## F-0044 · R-0038 · major

**Finding.** Entry and stop each get a fresh allowance in the same minute. Individual fills pass the per-order rule. Gross participation exceeds a single account-level budget. Reserve volume across all legs, cancel remaining entry on a stop and carry unfilled exits forward. Register corrected runs for both sides.

**Evidence given.** Across 3878 orders, 575 minutes exceed 10% of min(actual, trailing 60-minute mean). 327 exceed 10% of actual volume alone. Order 304 at 2014-12-26T04:15 UTC bought and sold 0.01287012 BTC each way on 0.1287012 BTC printed, or 20% gross. See participation.txt and rivals.txt.

**Answer: fixed.** Correct. Recounted from the fill log without the engine: 575 minutes above the shared limit, 327 of them above 10% of the real volume, largest share 20%. Now one allowance per account and minute covers the purchase, the stop, the target and the forced sale. The purchase takes its share first, then the stop, then the target. When the stop is reached, the rest of the purchase is cancelled and the unsold rest waits for later minutes at their prices. engine/participation.py adds up the fills of every simulated path again, for the rule, its rivals, holding and all variations, and stops the run if one minute is above the limit. R-0038 is flagged and off the tradable track. Its report is unchanged. E-0023 was registered before it ran, with the same settings and dates. R-0046: 0 minutes above the limit, -40.16% a year instead of -40.22%, -656,289 dollars instead of -657,309, Sharpe gap -0.048 (p = 0.408) instead of -0.028 (p = 0.649). The verdict is the same.

**Tests.** test_f0031_a_stop_in_the_buying_minute_waits_for_volume_that_is_left, test_f0031_a_partly_used_minute_leaves_the_rest_to_the_stop, test_f0031_the_rest_of_a_stop_waits_through_empty_minutes, test_stop_and_target_in_one_minute_use_the_volume_once, test_the_volume_audit_adds_up_all_orders_of_a_minute, test_both_engines_agree_when_orders_crowd_into_the_same_minutes. tools/independent_check_orders.py rebuilds every fill from the raw minutes.

Commit `9fddbab`.

## F-0045 · R-0038 · minor

**Finding.** Stop monitoring starts at the first fill. The profit target starts after the last entry fill. Specify this asymmetry before rerunning or activate a causal target as partial fills arrive. Define handling for a fill already below the stop.

**Evidence given.** In 40 orders a later entry minute before completion had a high above a provisional 1.5R target from prior fills and a low above the stop. This flags ambiguity, without assuming those targets would fill. 27 average entries were at or below the stop. See crosscheck.txt.

**Answer: fixed.** Correct, and worse than described. The old target used the average of all entry fills and started after the last one. Nobody knows which fill is the last while it happens, so this was a look-ahead. Now the target exists from the minute after the first fill, uses the average paid so far and moves with each further fill. It sells only what was held before the minute began, and reaching it cancels the rest of the purchase. For fills below the stop (27 average entries in this run): if the stop is reached before anything was bought, the order is cancelled, and a minute that opens at or below the stop buys nothing. One case remains on purpose. If a minute opens above the stop and falls through it, the purchase still counts first, at the minute's average, and the stop sells after it. That is the unfavourable order. The rules were written in docs/EXECUTION.md before any new return was seen.

**Tests.** test_f0032_the_target_follows_the_average_paid_so_far, test_f0032_a_target_sells_only_what_was_held_before_the_minute, test_f0032_an_order_is_cancelled_when_the_stop_is_reached_before_any_fill, test_f0032_nothing_is_bought_in_a_minute_that_opens_below_the_stop, test_the_look_ahead_check_catches_a_target_that_knows_the_final_average.

Commit `9fddbab`.
## Points made only in the audit's README

| Point | Answer |
|---|---|
| Sum the volume of all orders of a minute, for the rule and every comparison, checked apart from the engine | Done in `engine/participation.py`. R-0051 alone checked 255 paths with 13.6 million fills. It stops the run if one minute is above the limit |
| Test a full purchase and a stop with nothing left, a partly used minute, a gap without volume, stop and target in one bar | Done, four tests with numbers worked out by hand |
| Say which orders exist before a minute starts | Done, as a table in [EXECUTION.md](EXECUTION.md) |
| Say when the target starts, and do not use the final average early | Done, see F-0032 |
| Keep the old reports and plan, register corrected runs, show both side by side | Done. The table in [ROUND_3.md](ROUND_3.md) comes from the logs through `tools/compare_fill_rules.py` |
| Do not choose a fill rule by its profit | The rules were written down and tested on made-up prices first. Where the order of events is unknown, the unfavourable one is used |
| Main numbers use daily Sharpe ratios, the main test monthly ones | Pages now show both, for the rule and for every comparison |
| Growth of a refilled account is an index, not money | Pages say so, and give the dollars and the new money needed |
| The correction for many ideas only looks for improvement | Said on the dashboard, in `quantlab multiplicity` and in METHODS.md |
| R-0033 and R-0035 are the same path with two questions | The program names such groups itself: R-0043, R-0046 and R-0051 |
| New York +2.413 against -2.084 basis points | Both recalculated and equal. The second is now in every report as the average price move of a trade |

The audit names another SHA-256 for the ZIP than the one that was sent. Its result hashes all match the reports, so the content is the same. The file was probably packed again on the way.

Its scripts were read but not run. Its counts were recalculated from the saved fills with separate code, and all agree.

## Found on our side while building 1.5

| Mistake | Effect | Found by |
|---|---|---|
| The new comparison of clock times left out sessions whose first order failed and a later one traded | One side test of R-0041 and R-0042. Fixed, repeated as R-0051 and R-0052, and the run now stops if the two sets of trades differ | Reading the first results: 3,820 trades instead of 3,889 |
| An event test that is "supported" would have been called "lost money, but less than its benchmark" | Wording on the dashboard, before delivery | Reading the first results |
| The check for the future did not notice the target's look-ahead | Moments inside buying windows are now checked too | Writing the test for F-0032 |
