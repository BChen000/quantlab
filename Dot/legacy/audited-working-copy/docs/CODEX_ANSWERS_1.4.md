# Answers to Codex's review of QuantLab 1.3

25 December 2026. Nine findings on R-0015 to R-0020. All nine are right in substance; one detail in F-0022 is not. The same answers are in the history (`quantlab findings F-0023`). Results of the new experiments: [ROUND_2.md](ROUND_2.md). The new engine: [EXECUTION.md](EXECUTION.md).

## F-0017 · R-0015 · note

**Finding.** Report how often the learned rule changes the result of the simpler rule. Avoid generalizing to other horizons or to short selling.

**Evidence given.** Only 4 of 217 monthly returns differ from fixed momentum. The primary comparison with holding has a Sharpe difference of -0.153, 95% interval [-0.692, 0.385], p = 0.500.

**Answer: fixed.** Agreed, and the count is right. Every comparison between two daily or monthly rules now reports how many decisions were compared and how many differ, in the JSON (decisions_compared, decisions_that_differ) and in one sentence on the page. R-0015 keeps its text. Reproduced with the current code it shows 3 of 218 decisions that differ from fixed momentum, next to the 4 months with a different return. Nothing is said about other horizons or short selling.

**Test.** test_an_order_experiment_runs_reports_and_reproduces checks the new fields.

Commit `132ea17`.

## F-0018 · R-0016 · minor

**Finding.** Use the actual return frequency in the rotation diagnostic. Its basis label is hard-coded to daily even on monthly data. Add a frequency regression test.

**Evidence given.** R-0016 uses 1,143 monthly returns and 1,142 nonzero rotations. result.inference.signal_shift_test.basis says daily returns. The observed value agrees with the monthly Sharpe of 0.468542.

**Answer: fixed.** Correct. rotation.py always wrote 'daily returns'. It now writes the frequency of the data. No number changes, only the label. The stored report of R-0016 is kept as it was, and the difference is listed when it is reproduced.

**Test.** test_f0018_the_shifted_signal_test_names_its_own_frequency, for monthly and daily data.

Commit `132ea17`.

## F-0019 · R-0016 · note

**Finding.** Keep this run on the reference track and describe the learned rule as equivalent to fixed momentum for these observations.

**Evidence given.** Zero of 1,143 monthly returns differ. The primary comparison with buy and hold gives p = 0.905.

**Answer: accepted, nothing to change.** Agreed. The run stays reference only. All 1,144 decisions are equal to fixed momentum, so on these data the two are one rule, and docs/ROUND_1.md now says so.

Commit `132ea17`.

## F-0020 · R-0017 · note

**Finding.** Treat these as one family of hypotheses. Do not count the second signal as independent evidence for moving-average timing.

**Evidence given.** Only 2007-12-31 and 2015-12-31 differ in 268 decisions. Four monthly returns differ. The Sharpe gap against holding is +0.257, 95% interval [-0.238, 0.752], p = 0.261. The rotation now uses 266 nonzero shifts over 267 held months.

**Answer: fixed.** Agreed. The program now finds this by itself. Two executable runs on one market that agree on at least 95% of their decisions are named together in quantlab multiplicity and on the dashboard: 'R-0007 and R-0017 make the same decision at least 99% of the time'. The correction for luck still counts them as two tries, which is the strict choice. The same check finds that R-0033, R-0035 and R-0038 of round 2 share their entries.

**Test.** test_nearly_identical_rules_are_named_as_one_piece_of_evidence.

Commit `132ea17`.

## F-0021 · R-0018 · note

**Finding.** Keep the every-night comparator visible. Comparing an overnight-only rule to continuous ownership answers a different question from isolating the streak effect.

**Evidence given.** Three declines produced 3.346% annual growth versus 3.373% every night, with a monthly Sharpe comparison p = 0.617. The primary p-value against continuous ownership is 0.733.

**Answer: accepted, nothing to change.** Agreed. The every-night row stays in the report, and docs/ROUND_1.md gives its p-value of 0.62 beside the main one. The new engine goes further: since version 1.4 an experiment can name such a control as its main test, and round 2's tests of DOT-X3.3 and DOT-Y3.2 to Y3.5 do.

Commit `132ea17`.

## F-0022 · R-0019 · minor

**Finding.** Label this a timing proxy in the headline and include a matched one-session control before drawing conclusions about the original signal.

**Evidence given.** The executed version enters next open and exits on the following open unless the signal repeats. The original asks for pre-auction entry and next-close exit. No rival row tests the original timing. The primary Sharpe difference is -0.357, 95% interval [-0.934, 0.220], p = 0.182.

**Answer: fixed.** Agreed on the label and the control, with one correction. The report did have a row with the original timing: 'Trade at the signal close' in the table of other assumptions. What was missing was a control with the same holding time. Two new experiments supply it. E-0010 has 'timing proxy' in its title and is tested against buying after any falling session, from one open to the next: 2.28% against 3.05% a year, Sharpe gap -0.05 (-0.42 to +0.31), p = 0.76 (R-0031). E-0011 does the same from the signal close to the next close and is reference only: 3.65% against 3.82%, gap +0.01 (-0.34 to +0.36), p = 0.95 (R-0032). The five-day low adds nothing visible in either. The original question, a price seen just before the auction, stays open until minute prices of SPY are free.

**Test.** test_the_opening_low_control_buys_after_every_falling_session.

Commit `a6ccf35`.

## F-0023 · R-0020 · major

**Finding.** The full position fills at a single 00:05 price with fixed costs regardless of order size. Flag this run as capacity-unverified. Register a new size-aware test using minute liquidity, fees, impact and delayed or partial fills. Apply the same constraints to comparators. Do not use the completed day volume to size an order at its start.

**Evidence given.** The 2023-10-14 buy implied 372.82 BTC at $26,882, about $10.02 million, against 421.72 BTC of reported venue volume that day. Assuming the volume column is BTC, 89 of 156 changes exceeded 5% of the entire day. paths.py reconstructs each order. The 5% cutoff is a descriptive flag, not a calibrated fill limit.

**Answer: fixed.** Correct, and the most important finding so far. Recalculated from the minute file: 372.82 BTC on 14 October 2023 against 421.72 BTC traded that day. R-0020 is flagged capacity_unverified with a link to this finding. It moves to the reference track, its report is untouched, and it still counts as an attempt in the correction for luck. A new order engine was built and tested first (docs/EXECUTION.md). Orders start five minutes after the signal and take at most 10% of the smaller of the average of the last 60 finished minutes and what really traded in the minute. Empty minutes fill nothing. Impact follows the square-root law, with volatility and volume of the 30 finished days before. The fee follows the account's own 30-day volume. What is left is cancelled and decided again the next day. The volume of the current day is never used to size an order. E-0009 repeats the test with the same signal, and holding and the channel rule trade under the same limits. R-0030: 48.96% a year against 40.22%, Sharpe gap +0.10 (-0.20 to +0.41), p = 0.46. Costs rise from 0.45% to about 1.0% a trade. About $100,000 is the largest workable size, and $1 million gives up 3.6 points a year. Runs without the new engine now get a size check. Above 1% of the 30-day average volume they become reference only.

**Tests.** tests/test_order_engine.py, and tools/independent_check_orders.py rebuilds all 318,788 fills from the raw minutes.

Commit `a6ccf35`.

## F-0024 · R-0020 · minor

**Finding.** Distinguish the BTC/USD long-or-cash proxy from the BTC/USDT long-short idea. Mark the matched randomized-level comparison outstanding.

**Evidence given.** The input uses Bitstamp BTCUSD. A downward cross exits to cash. The sole rival is a 20-day closing-price channel, with a monthly Sharpe gap of -0.0174 and p = 0.898.

**Answer: fixed.** Agreed. The notes of E-0009 say that it trades BTC/USD and moves to cash, while the idea names BTC/USDT and also goes short. The comparison with randomised levels is no longer outstanding. Every day's peaks are moved by the same number of the 200 grid steps, for all 199 possible moves, which keeps their number, spacing and speed and breaks their link to past prices. The rule has a Sharpe ratio of 0.94 against 0.61 on average, and nine moves do at least as well: p = 0.05, one-sided and before any correction. Short selling is still not tested. It needs funding or borrowing costs over the whole period.

**Tests.** test_moving_the_levels_by_nothing_gives_the_original_rule and test_levels_move_by_exactly_the_shift_and_wrap_round.

Commit `a6ccf35`.

## F-0025 · R-0020 · minor

**Finding.** Model uninvested exchange cash explicitly. An annual five-point haircut does not generally give zero yield. Label the final month of assumed cash data.

**Evidence given.** The risk-free file ends in October 2026. November 2026 is carried forward. data/cash.py multiplies bill growth by exp(-annual_rate * days / 365), so using 0.05 can produce negative cash returns.

**Answer: fixed.** Correct on all three points. Idle dollars now have their own setting. In E-0009 they earn nothing, and a second row pays the Treasury bill rate: 48.96% against 50.06% a year. The yardstick stays Treasury bills. The old haircut rows now say that cash 'can be below zero'. Every report names the months whose bill rate was not published yet and the month used instead, here November 2026 with the rate of October.

**Test.** test_idle_cash_can_earn_nothing_while_the_yardstick_still_does.

Commit `132ea17`.
