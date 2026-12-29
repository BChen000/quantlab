# BTC intraday research · Signals, fills and costs · 27 Dec 2026

**27 December 2026 · One-time public review.** Ten social sources and seven papers point to two useful questions for QuantLab. Can the bot measure buying pressure correctly across feeds? Can a BTC signal survive the delay and cost of getting filled? No strategy here has demonstrated a tradable edge for QuantLab.

**Best first study to design** · Compare the first minute of each UTC quarter hour with the same venue’s other minutes. The clock is known in advance, the time labels can be audited, and the test needs no subjective chart reading. Treat the order-flow ideas as extensions of existing work.

[Project handoff](https://chatgpt.com/space/page_86e5a2b933e88191bb190f22f4d4ba7e) · [Original source log](https://chatgpt.com/space/page_3bbc89cbbbf88191b9af3377607937f5) · [Prior hypothesis map](https://chatgpt.com/space/page_4a2dfe3db5548191a1b7a3735a38a51f)

# What the bot needs to get right

**A feed can reverse the signal.** The [Coinbase Exchange match message](https://docs.cdp.coinbase.com/exchange/websocket-feed/channels) describes the resting order. A sell means a buyer took the offer. The [Kraken v2 trade message](https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/trade) reports the aggressor directly. For a market buy of 3 BTC followed by a market sell of 1 BTC, both feeds should give signed flow of +2 BTC and normalized imbalance of +0.5. Treating both fields alike produces −0.5 on Coinbase.

**Displayed depth can disappear before an order arrives.** [Albers and colleagues’ latency study](https://doi.org/10.1080/14697688.2025.2515933) ([Oxford copy](https://ora.ox.ac.uk/objects/uuid%3Acdab1de2-7576-42e2-abae-ab12371eba76/files/rs4655j600)) found that shortfalls depend on the state of the book and on latency. A market order may pay more than expected. A marketable limit order may miss the move. [Their passive-order study](https://arxiv.org/abs/2502.18625) also links higher fill probability to worse subsequent moves on a Bitcoin perpetual. Keep all decisions, including partial and missed fills. These studies inform the simulator design. They do not supply spot fill probabilities.

**Prediction and profit need different tests.** [Jha et al.](https://arxiv.org/abs/2010.01241) report 71% two-second classification accuracy in their abstract. The [linked repository](https://github.com/Globe-Research/deep-orderbook) reports 76%. Resolve version, target, sampling and no-change handling before using either. [Ayush Pandey](https://www.linkedin.com/posts/ayushk2s_bitcoin-quantitativefinance-openinterest-activity-7502391419031171072-0H1p) reports up to 56.9% wins on BTC open-interest divergence and a losing lowest-frequency version. The post does not establish that both figures describe the same setting.

# Two proposed studies

These are QuantLab design suggestions. They have no ledger IDs, frozen parameters, qualified dataset, assigned holdout or execution permission.

## 1. Does the quarter-hour effect survive executable prices?

[Shanaev, Vasenin and Stepanov](https://doi.org/10.1016/j.heliyon.2023.e14236) ([full text](https://researchportal.northumbria.ac.uk/ws/portalfiles/portal/121797908/1_s2.0_S2405844023014433_main.pdf)) report an average 0.58 basis points in the boundary minute in their 2021 analysis. That is 0.0058% before implementation costs. At that magnitude, an all-in cost of 0.58 basis points per round trip would consume the average move. Their simulation relies on Bitfinex rolling fee tiers. The smaller January–August 2022 estimate in Table 7 is a regression result. It does not repeat the entire execution simulation.

[Hansen, Kim and Kimbrough](https://doi.org/10.1093/jjfinec/nbac034) identify periodic variation in volume and volatility. That gives an alternative explanation for activity around the clock boundary. More activity by itself does not tell the bot whether to buy.

**Mechanism.** On one preselected BTC/USD spot venue, label each minute by its UTC start. Let Q equal 1 for minutes 00, 15, 30 and 45. Compare one-minute log midpoint changes for Q = 1 against Q = 0 within the same UTC hour and day. Report signed changes, absolute changes and volume separately. Record missing intervals. Never move the event label to whichever minute looks best.

**Execution.** For a separate economic comparison, fix a small unlevered size and submit a hypothetical long entry at the boundary. Use available ask depth after a prespecified delay, then bid depth after the exit decision 60 seconds later and the same delay. Compare with an identical schedule shifted five minutes and with cash. Charge both fees and size-dependent slippage. Never double-count a spread already in the quotes. Unresolved exits carry inventory risk.

**Failure.** Require positive net returns and a positive difference from the shifted schedule with multiplicity-adjusted uncertainty on fresh dates. If only absolute moves or activity increase, keep the clock as a liquidity control. Unknown end-versus-start labels, unverified fees or inadequate depth make the economic result ungradable.

## 2. Does stalled selling add information beyond order flow?

The [Champs Crypto](https://www.youtube.com/watch?v=6HtogS76PO4) and [shinigamiXBT](https://www.youtube.com/watch?v=b0eKNmW8KdM) tutorials and [BTCUSDT discussion](https://www.reddit.com/r/algotradingcrypto/comments/1nxfo39/observing_btcusdt_order_flow_shots_from_todays/) describe variants of a selloff that stalls or reverses. [Pandey’s trade-flow post](https://www.linkedin.com/posts/ayushk2s_bitcoin-quantitativefinance-orderflow-activity-7501489223137492992-cuAz) suggests flow depends on horizon. Treat the overlapping explanations as one line of inquiry under DOT-R3.2. Compare against DOT-R3.1 and the fill concerns in DOT-R3.3 and DOT-I1.2. A level reclaim also overlaps DOT-Y2.3.

**Measurement.** A possible spot-only proxy uses the last completed 60 seconds. Give aggressor buys sign +1 and sells −1. Let D equal signed volume divided by total volume. No volume means missing. For best-bid size B and best-ask size A, define I = (B − A)/(B + A) when both quotes are valid. Keep D, resting imbalance I and event-based order-flow imbalance distinct.

**Comparison.** Flag heavy selling with high volume but unusually little midpoint decline. Set cutoffs from training data only. Compare a five-minute forecast using lagged returns, time of day, spread, depth, I, D and volume against the same model with the stall indicator. This tests whether the combination adds anything. A discretionary chart level, liquidation label or cross-market signal is a separate variant.

**Failure.** Drop the feature if it fails to improve held-out forecast error or if a fixed long/cash rule fails after costs compared with the same rule without the feature. Evaluate all eligible decisions, including missed and partially filled ones. Keep the original BTC opening-range losses archived.

# What the sources actually show

## Three YouTube tutorials

**[Champs Crypto · ExoCharts](https://www.youtube.com/watch?v=6HtogS76PO4) · 15 October 2026.** At [28:37](https://www.youtube.com/watch?v=6HtogS76PO4&t=1717s) the creator explains cumulative volume delta (CVD), at [37:16](https://www.youtube.com/watch?v=6HtogS76PO4&t=2236s) pairs it with open interest (OI), and at [52:59](https://www.youtube.com/watch?v=6HtogS76PO4&t=3179s) and [1:14:19](https://www.youtube.com/watch?v=6HtogS76PO4&t=4459s) describes a reclaim after a selloff. The preferred conditions are discretionary. The description discloses a WEEX affiliate relationship.

**[shinigamiXBT · Kokeshi session](https://www.youtube.com/watch?v=b0eKNmW8KdM) · 9 August 2024.** At [1:17](https://www.youtube.com/watch?v=b0eKNmW8KdM&t=77s) the discussion separates weak participation from absorption. At [36:15](https://www.youtube.com/watch?v=b0eKNmW8KdM&t=2175s) the speakers interpret large selling followed by a bounce, and at [52:14](https://www.youtube.com/watch?v=b0eKNmW8KdM&t=3134s) discuss a fast reclaim and OI decline. The charts are needed to identify exact levels. The description promotes a course, community and mentoring.

**[quantlabs · AI Bitcoin bot](https://www.youtube.com/watch?v=KPeZUqn7aX8) · 5 January 2026.** At [11:40](https://www.youtube.com/watch?v=KPeZUqn7aX8&t=700s) the speaker describes CME data in an earlier analysis. At [22:10](https://www.youtube.com/watch?v=KPeZUqn7aX8&t=1330s) he outlines the book, order and strategy components. At [26:08](https://www.youtube.com/watch?v=KPeZUqn7aX8&t=1568s) and [27:14](https://www.youtube.com/watch?v=KPeZUqn7aX8&t=1634s) he describes simulated input for the engine. The package is promoted for sale. The demonstration supplies no measured execution latency.

All three reviews used the public YouTube transcript panel and descriptions. Caption authorship was unclear and some terms appear mistranscribed. The cloud player stalled or showed ads, and frame captures timed out. No chart or audio was verified.

## Three Reddit discussions

**[MathematicianNew4552 · BTCUSDT flow](https://www.reddit.com/r/algotradingcrypto/comments/1nxfo39/observing_btcusdt_order_flow_shots_from_todays/) · 2025-10-04 UTC.** Describes growing volume, rolling signed flow and price stalling despite large trades. Fading volume informs exits. The same stall may precede exhaustion or a break. The screenshots remain unverified. Test incremental value against flow and liquidity alone. Author promotes an in-house tool.

**[Excellent_Yogurt2973 · BTC/USDT spot](https://www.reddit.com/r/algotradingcrypto/comments/1qn4f94/intraday_btcusdtwhere_does_it_pay/) · 2026-01-26 UTC.** Reports disappointing results for spot breakouts, reversal rules and regime filters after costs. Use as a warning about turnover and small samples. No reproducible trades or fee schedule. Leave archived opening-range runs closed. An unrelated promotion in replies was excluded.

**[Immediate_Finish6422 · BTC forecast bands](https://www.reddit.com/r/algotradingcrypto/comments/1xu8sx0/every_direction_model_i_built_lost_to_price_stays/) · 2026-11-12 UTC.** Reports weak one-hour point forecasts and proposes volatility-based prediction intervals. Score interval width and separate upper and lower misses. Overlapping forecasts require dependent-sample inference. The linked scoring tools do not verify the forecasts. Author links their own forecasting project. The [evaluation repository](https://github.com/pelusoft/btcforecaster-eval) describes interval scoring and a baseline. [Guo et al.](https://arxiv.org/abs/1802.04065) motivate an exponentially weighted volatility baseline. Measure misses in each tail as well as coverage. Wide bands can score well on coverage alone.

## Four LinkedIn posts

**[Harman Hora · spot and perpetual flow](https://www.linkedin.com/posts/harmanhora_bitcoin-order-flow-snapshot-price-is-activity-7387513323426066433-jMSc) · exact date unavailable.** Interprets price rising alongside buying in perpetuals and selling in spot as a warning of reversal. One selected event. Require the exact venues, quote currencies, synchronized clocks and aggregation method. Keep derivative inputs separate from spot. No clear commercial relationship in the reviewed text.

**[Ayush Pandey · CVD horizons](https://www.linkedin.com/posts/ayushk2s_bitcoin-quantitativefinance-orderflow-activity-7501489223137492992-cuAz) · exact date unavailable.** Reports short bursts reversing and persistent pressure continuing. Says trade flow adds little beyond the resting book. Compare fixed windows to a depth-only baseline. Nested windows share observations. Venue, labels, code and costs remain unresolved. Author reports own model comparisons.

**[Ayush Pandey · OI divergence](https://www.linkedin.com/posts/ayushk2s_bitcoin-quantitativefinance-openinterest-activity-7502391419031171072-0H1p) · exact date unavailable.** Reports up to 56.9% wins and a compound annual return of −14.6% for the lowest-frequency implementation. A useful counterexample to selecting models on hit rate. The figures may describe different variants. No independent reproduction. Same author and research series as L02.

**[Amberdata · BTC liquidity by hour](https://www.linkedin.com/pulse/rhythm-liquidity-temporal-patterns-market-depth-amberdata-cwhfc) · 2025-10-09.** Reports hour-of-day variation in quoted depth on Binance BTC/FDUSD during July and August 2025. Control for UTC time when estimating execution costs. A short single-pair sample cannot supply BTC/USD fills or universal trading hours. Market-data vendor promotes its services.

[CME’s definition](https://www.cmegroup.com/trading/about-volume.html) counts each outstanding contract once even though it has two sides. A CVD or OI change cannot identify the positions or motives of individual traders. [Albers et al. on cross-market price formation](https://arxiv.org/abs/2108.09750) study a 500 ms horizon across fragmented Bitcoin markets. Any cross-venue version would need aligned local receipt times, units, fee tiers and explicit stale-quote cutoffs.

# Review before any intraday import

**Provenance and scope.** Preserve source IDs, dates, access, versions and commercial incentives outside the worker. Cross-check each proposed mechanism against all 39 existing ideas. Require a reviewed, closed intraday schema for one named spot instrument and venue. Reject hidden benchmarks, unknown dependencies, outside code and performance payloads. BTC/USD, BTC/USDT, BTC/FDUSD and perpetuals have distinct economics.

**Timing and completeness.** Record exchange time, local receipt time, clock uncertainty, event ID, feed, pair, side convention, size unit, window boundaries, last valid snapshot and decision time. Reject duplicate or missing events, unknown clocks and stale state. Reconcile missed trades before future decisions. No retroactive feature changes. Coinbase reports replacement sizes in level 2. [Kraken book updates](https://docs.kraken.com/exchange/api-reference/spot-websocket-v2/book) must be processed sequentially and checked against the top-ten checksum.

**Validation.** Qualify lawful retention and reproducibility first. Freeze venue, latency, sizing, fees, exit handling, estimand, training and validation dates, untouched test dates and failure criteria before viewing any new outcomes. Purge overlapping labels across splits, use time blocks for uncertainty, account for all attempted variants and retain failures. Do not use a later realized fill to choose an earlier signal.

**Checkpoint.** The saved V4 archive, gate and pin manifest matched the handoff hashes. All 25 pinned artifacts matched. Each of the 38 imported IDs matched its archived family and source URL hashes. H-0001 is the 39th record. The archived queue is empty and paused and permits daily and weekly bars only. The M3 session was unavailable, so current local state remains unverified.

**Scope of this review.** All five handoff leads were located. Public X and Instagram searches yielded no additional verifiable first-party post for this batch. The two repositories were read at README level only. Three LinkedIn posts had relative dates. The companion dry run passed 19 synthetic checks in a separate Linux workspace. No external code ran, no market data was fetched and no changes were made to V4, the sealed ledger, the 25 quarantines or the protected holdout.

**Next local step.** Recheck the M3 release evidence and worker status read-only. Compare the saved notes with any later local registry updates. Verify the video charts against their timestamps when playback is available. Keep any intraday schema review separate from the existing deployment.
