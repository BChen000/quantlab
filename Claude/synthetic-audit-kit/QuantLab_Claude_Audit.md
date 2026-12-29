# QuantLab | Independent audit for Claude Code

**27 December 2026 · BTC/USD intraday · Review the evidence before recommending any changes**

Claude, act as the independent reviewer of ChatGPT and Dot’s work. Run the audit now. Challenge this brief too. First write down what the design requires, build your own reference calculation, then compare it to the supplied findings. Deliver a ranked bug report, runnable regression tests and a verdict for each part of the system. Preserve the originals.

## What we are building

The long-term goal is an autonomous research and trading system for Bitcoin day trading. The immediate question is whether repeated AI research can discover a repeatable advantage on a single BTC/USD spot venue, long or cash, after fees, spread, slippage, latency and missed trades. A useful result can also be a well-supported rejection that saves more work.

The research loop should read original papers, trace social claims to evidence, reproduce the published rule, test one economically justified change at a time, look for useful new datasets and compare against simpler alternatives. Keep a permanent record of every attempt, including failures and discarded variants. Separate forecasts of price direction, volatility and execution quality. A gain on one metric does not establish a gain on another.

## Scope and starting point

1. On the M3, check `~/Desktop/QuantLab-audit-20261226/` for `btc-intraday-v1-synthetic/` and `btc-intraday-v1-protocol/`. Use a new unique child of `~/Desktop/QuantLab-BTC-Intraday-SYN-01-review/` for all review work. If the Mac is unavailable, use the attached code snapshot and label the result archive-only. If only the brief is available, perform the independent arithmetic, design and test review and identify exactly which code checks remain unverified.
2. Read local README, design, evidence and manifest files first. Compare current source hashes to the pins below. If Dot is still writing, record stable versions in isolation and report any drift separately. Check newer exploratory work through its authorized code, provenance and non-outcome metadata. Trace any conclusions to the code that produced them.
3. Use only reviewed synthetic code and invented events in an isolated, offline process with no network or project access. Use installed dependencies. Check the sandbox paths independently. The old Mac profile is path-specific. If isolation cannot be verified, continue static review and independent calculations. No downloads, installations, purchases, account access, provider connections, messages, orders or trading.
4. Preserve the original project, audited checkout, evidence, 39 hypothesis IDs, all 25 quarantined BTC runs and paused V4 queue. Keep the missing minute snapshot and its raw archive untouched. Leave all protected windows, SPY and proxy outcomes sealed. Verify preservation with authorized metadata only. Never open a database or a market or return file for this audit. Write proposed fixes and tests separately. Do not merge, activate or modify Dot’s work.

The owner reported sending Dot a newer Stage 1 instruction. Check its actual wording if available. Distinguish a stale project note from a technical or data-use limitation. This audit gives no new data permissions. An exploratory study can use approved bars or trades for suitable questions with explicit cost assumptions. Keep those estimates separate from evidence of executable fills. Require a new dataset ID, provenance, permitted use and retention, disjoint dates and point-in-time availability. Flag any unsupported access claim. Reserve claims about profitability for an independently validated study with fresh evidence.

## Reconstruct the experiment independently

- **QH** buys at each UTC quarter-hour and schedules exit 60 seconds later. Compare to cash and an independently replayed schedule shifted five minutes. Keep all 96 daily opportunities, including misses. Check the epoch and the integration script’s one-second initial offset.
- **A-FLOW** tests whether high sell volume with unusually little price decline predicts a rebound. Every five minutes compute signed aggressor imbalance D over the last completed minute. Fit the contemporaneous return model using only training observations. Flag D at or below its 20th percentile, volume at or above its 80th and residual at or above its 90th. Compare the baseline ridge model to the same model plus that flag for the next five-minute return. Use the lagged feature vector as a timing control. Verify that the previous exit, acknowledgment and retries can overlap the next decision. An unresolved position cannot disappear when the clock advances.
- **Execution** starts from $100,000 of simulated cash and $1,000 requested per opportunity. The draft uses a 10% shared level cap, 10 bp adverse band, 250 ms base arrival delay and 1 s maximum quote age. Verify the 100 and 750 ms cases, both fees and spread charged once. Reconcile cancellations, latency, depth, cash, inventory and residuals event by event. Passive orders remain unsupported until queue behavior is proven.
- **Statistics** use `10,000 × total net USD / (1,000 × scheduled decisions)`. Reconstruct one paired result per decision. Keep cash, missed and partial outcomes. Flag unresolved inventory or gaps near fills as ungradable. The draft requires at least 99% coverage, 30 completed trades and positive net under severe costs. QH margins are 1 bp net and 0.25 bp over the shifted schedule. A-FLOW requires over 1% baseline MSE reduction, 0.10 bp net and 0.05 bp over baseline. Verify strict inequalities, units and lower bounds.
- Exercise the proposed 90/30/90-day chronological design on synthetic fixtures only. Purge overlapping dependencies including late fills, enforce the 11-minute minimum embargo and extend for longer spans. Fit transformations on training only. Reproduce the proposed joint seven-day circular block bootstrap with 10,000 draws, PCG64 seed 26122027, one-sided 97.5% lower bounds, maximum endpoint p per family and Holm across the two frozen families at 5%. Confirm zero-variance and zero baseline MSE cases cannot pass. Track additional searches separately.

## Four findings to try to disprove

The saved synthetic archive passed its 17 replay and 5 statistical tests. Four of seven **additional test methods** failed, with six failing assertions including subcases. Check whether newer code already resolves these. Do not assume an issue affected a reported return without tracing the call path.

| Priority | Reproduction in the saved version | What a safe evaluation requires |
|---|---|---|
| High | In `replay.py`, submit 10 lots at a $10,000 ask. At the exact arrival time remove it and set $10,020, outside the 10 bp band. Call `receive` first and get 0 lots. Call `advance` first at the same timestamp and get 10. Both runs report good integrity. | Enforce one documented tie order at the scheduling boundary or mark the inconsistent path invalid. Verify callers, including batched feeds. |
| High | In `synthetic_statistical_gate.py`, `family_decision` takes the maximum before validating every p. Supply p values 0.001 then NaN or −0.5, with passing bounds. The family passes with adjusted p 0.002. Reversing the NaN order triggers an error. | Validate every input, its type, range, finite value, endpoint identity and units before aggregation. Repeat with reversed order. |
| High if used for approval | With only QH net present, p 0.001 and lower bound 2 bp, the helper can pass. Supplying the shifted endpoint explicitly as missing fails. The generic helper has no required endpoint list. | Verify that a caller enforces the exact named endpoints, fixed margins, coverage, trade count and stress outcomes. If none exists, record a release gap. |
| Medium | `Instrument.validate` accepts `1.0` and `True` for the quote atom multiplier. A float input changes cash from integer to float. | Enforce integer units at the boundary. Stress large notionals and rounding. |

## Check what the earlier evidence actually proves

- Recompute the earlier hand example. Buy 0.01 BTC at $10,000, sell at $9,998 and pay 40 bp each side. Exact continuous P&L is −$0.81992. With $0.001 atoms and fees rounded upward on each fill, the simulator correctly reports **−$0.820**. Test both conventions separately.
- The 34,560 trips are four planted price paths repeated 8,640 times each with a fresh account per attempt. They check arithmetic. Build a continuous timeline with missed entries, retries, varied depth, signal overlap, delayed responses and the shifted comparator. Verify changing future events leaves decisions and fills through the cutoff unchanged.
- Compare `synthetic_cost_calibration.js` with `synthetic_replay_integration.py`. At zero gross move, 80 bp fees and 2 bp per side, unrounded loss is 164 bp of requested size or 162.66588 bp of cash spent. The tick-rounded fixture loses 164.01 bp of requested size. Label denominators explicitly. Resolve whether size is floored using mid, ask or all-in budget. At a $100,020 ask, ten 0.001 BTC lots cost $1,000.20 before fees.
- A bid deletion at an absent price can refresh an unchanged old ask. A trade matching the full displayed ask followed by a bid-only update also allows a buy. Determine whether the feed contract proves the ask remains executable. Treat these as conditional risks until the actual update semantics are known.
- Recreate the missing-schedule mutation. Its original test errored with a KeyError when the guard was removed. Distinguish controlled rejection, unexpected crash and a surviving defect. The existing statistical fixtures use Python Random. The full proposed PCG64 study and continuous strategy evaluation still need independent evidence.

## Test the AI search itself

Use the four research handoffs as leads. Their stock, futures and on-chain results do not establish a BTC/USD edge.

1. **reseairch** supplies the strongest idea. Repeat all selection steps on histories with no planted predictive relationship. Include rejected settings, the timing search, retraining, model choice, stops and cost screens. Compare the winning score against the distribution of winning scores. Preserve the relevant dependence, volatility, intraday seasonality and feed gaps. Define which relation the placebo breaks. Record seeds, software, prompt versions, search budget and stopping rule. Never shuffle individual ticks indiscriminately.
2. **arch** offers a second check for a fixed set of aligned rules. For an equal-budget comparison use negative daily net performance as the loss, supply the benchmark separately and report sensitivity to block length. Keep this diagnostic separate from the registered family tests. See [SPA documentation](https://arch.readthedocs.io/en/latest/multiple-comparison/multiple-comparison_examples.html) and [Sullivan, Timmermann and White](https://doi.org/10.1111/0022-1082.00163).
3. **Jev** suggests a decision log and hard limits outside the model. Log inputs as observed, decision, rejection reason, fill, costs and resulting position. Make stale data and unobservable results explicit reasons to wait. Keep the on-chain strategy out of this project.
4. Defer a broad model search. If reliable event data becomes available, compare a simple trade-count baseline to a clustering model such as tick for A-FLOW. For uncertainty intervals check coverage by regime and interval width. Count each PySR expression search as research effort. Evaluate Kronos or other forecasting models only with disclosed training cutoffs, a simple benchmark and a predefined decision they might improve.

**One candidate for the research queue.** With authorized sequenced trades and depth, ask whether bid depth recovering during a burst of aggressive sales improves the existing A-FLOW signal. On each eligible decision use only the previous minute. Compare the mean displayed size at the initial best bid over the last 10 seconds to the first 10 seconds, scaled by the initial size. A removed price counts as zero, and a feed gap invalidates the observation. Record that this measures net depth change, which cannot identify individual cancellations. Compare A-FLOW alone with A-FLOW plus this single feature at identical costs and timestamps. Control for current spread, volume, prior volatility and time of day. Reject added complexity unless it improves net performance on new evidence. Treat this as a related proposal, outside the frozen two-family study.

**Calibration example.** In the supplied toy test, each of 96 variants trades a single daily UTC slot for 90 days against a five-minute shift. Separate sets of 2,000 synthetic histories calibrate the cutoff, evaluate the search and test the frozen pick. Selecting the strongest variant made 1,887 of 2,000 clear a single-slot 5% cutoff. A best-of-96 cutoff reduced that to 96 of 2,000. None of the 2,000 selected rules had positive average net P&L with the assumed 24 bp round trip. This illustrates selection bias under one model. It does not estimate BTC behavior or the false-positive rate of QuantLab’s full protocol.

## Return the audit

Lead with the most consequential reproducible finding. Give separate verdicts for synthetic accounting, replay timing, statistical approval, exploratory data readiness and evidence of profitability. For each issue show the source version, file and line, smallest input, expected and observed outcome, consequence, affected outputs, proposed fix and regression test. Mark disproved concerns, assumptions and untested items. Supply exact commands, environment, seeds, hashes and logs. Propose the smallest next experiment that could change the decision. Provide a concise update I can paste to Dot. Send nothing externally.

## Reference pins and optional companion

The companion ZIP contains this brief, a minimal code snapshot and test logs. Read `REPRODUCTION.md` before running anything. If you have only this brief, the table above is sufficient to reconstruct the probes from the M3 files.

- [Project handoff](https://chatgpt.com/space/page_86e5a2b933e88191bb190f22f4d4ba7e) · [Synthetic protocol](https://chatgpt.com/space/page_64a6d6a9f22081918c9d9f9609c5cc99) · [BTC discovery review](https://chatgpt.com/space/page_a5c0a1772f708191a16f449440b769f8). These are optional context links for the owner. The offline audit can proceed from local materials.
- Original synthetic review ZIP SHA-256 `0ce1c44a5099297011d7a6c70e6e0048330afb7f3b0484ac9cc4028c516b1e1c`
- Replay SHA-256 `c5d7818806cad41edd22fc2a95767eaa7f36b847b7aac634f055febf589f4184`
- Statistical helper SHA-256 `a16e518d52c3d22997e937bde046f53ab86a442ee692b628e6d1df4510eb404b`
- Historical audited commit `bce2d126c09856c502ead7632ca033ee556d83e5`
- Quarantined minute snapshot identifier `e9247ca4f9f7ac6d4ecc2273b9e37065335bceb5f8e1666e287461b75a94eb7d`
