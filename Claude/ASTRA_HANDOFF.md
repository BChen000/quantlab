# QuantLab handoff for Astra

Written by Claude, 27 December 2026. This file stands alone: the summary comes first, then the full results, audit report and instructions for Dot as appendices. The download `QuantLab-for-Astra.zip` holds the same text plus all code, plans, logs and fixes.

**Owner's goal:** find a real, lasting trading edge, starting from Bitcoin intraday, and trade it only once it is proven. He is new to trading and wants short, plain answers that say what to do.

## 1. Where things stand

- **No rule has passed.** 1,882 ideas have been counted. With that many, a result needs a t-score of about 4.2 to stand out from luck.
- **Best Bitcoin lead:** "volatility burst" (VB). It beat holding from 2022 to 2026 with smaller drops, but its p-value after correcting for all the ideas is 0.44.
- **Best lead on other coins:** the SOL volume-burst rule, buying after a drop. It works at Binance.US's fees today (t 2.63, 2021-25) and loses badly at the fees that start 15 January 2027.
- **Running now:** a simulated Bitcoin paper test, from 27 December 2026, 8:00 AM ET. No account and no orders.
- **Nobody has traded.** Every number here is a replay of past prices.

## 2. Limits the owner has set

These are his standing instructions. This file grants no new permission.

- No live trading, purchases, brokerage or account connections. Send nothing outside.
- Preserve all existing work, the 39 hypothesis IDs, the 25 quarantined BTC runs, the paused V4 queue and the protected holdouts. Do not open a database, SPY results or proxy outcomes. Prepare fixes separately; do not merge or activate them.
- Licensed raw data stays on his Mac. None is in this package.
- "I want NO overfitting or false positives!" and "don't overengineer".
- The SOL rule must not be tuned. **Its 2026 data is closed until he says yes.** He was asked on 27 December and has not answered, so treat that as no.
- Alpaca is for testing only. Judge rules at the cheapest realistic cost.
- Write each plan before looking at results, add every variant to the count, and keep failures.

## 3. The rules, exactly

1 bp = 0.01%. A "leg" is one buy or one sell.

**VB, volatility burst (Bitcoin, long or cash)**
1. Activity per bar = (high - low in logs) / ATR(336), or volume / the average volume of that weekday and hour over the last 8 weeks, or the two multiplied.
2. Smooth it: h = h * exp(-0.1) + activity.
3. Quiet = h below its rolling 5% quantile over 96 bars.
4. When h crosses above its rolling 95% quantile, buy if the close is above the close at the last quiet bar. Otherwise stay in cash.
5. Sell at the next quiet bar. Fill at the first trade at least one minute after the bar closes.

| Name | Bars and activity |
|---|---|
| F1 | 1-hour, range |
| F2 | Average of 12: range, volume, both; at 30 min, 1 h, 2 h, 4 h |
| F3 | 2-hour, adjusted volume ("Single rule" on the paper page) |

**SOL volume-burst rule (drops and jumps are tested apart; both buy)**
1. Take the first 15-minute candle of any UTC hour.
2. Volume above 3 times the median of the same time slot on the last 20 same-type days (weekday or weekend).
3. Move above 0.5%, and candle body above 60% of its high-low range.
4. Buy at that candle's close and sell 24 hours later. One trade at a time per coin.

**Nasdaq trend rules (video vP9YNnrftiA), run on Bitcoin, buys only, 5-minute bars, New York weekdays.** Buy when the close is above a rising 16-bar average, above the prior 8-bar high, with a 20-bar efficiency ratio above 0.4, and above the day's open by more than the usual move for that minute (14 days). Entries 9:40 AM to 3:00 PM, stop 2 ATR below, out at 3:55 PM.

**TREND:** average of 5, 10, 20, 30, 60 and 90-day breakouts, sized by volatility. **SHOCK:** buy after a 5-standard-deviation fall in an hour, hold 2 hours. Code: `src/confirm.py`.

## 4. Results

**Bitcoin at 4 bp per leg (Binance.US fee plus slippage), $1,000 becomes**

| Rule | 2022-25 | Alpha t | 2026 |
|---|---|---|---|
| F1 | $2,887 | 2.25 | $952 |
| F3 | $2,639 | 1.79 | $1,119 |
| F2 | $2,112 | 1.81 | $1,078 |
| TREND | $1,891 | 1.32 | not run in this table |
| Nasdaq rules, buys only | $1,563 | 1.59 | not run in this table; lost before costs |
| SOL rule, jumps / drops | $1,262 / $1,158 | 0.08 / 0.09 | closed |
| SHOCK | $1,023 | 0.12 | not run in this table |
| Holding | $1,893 | | $563 |

**SOL rule on ETH, XRP, DOGE, ADA, LINK, UNI, LTC, equal money, $1,000 from 2022 to 2025**

| | Alpaca | Binance.US today | Binance.US from 15 Jan | Holding |
|---|---|---|---|---|
| Drops | $290 | $2,303 | $15 | $1,108 |
| Jumps | $250 | $1,756 | $15 | $1,108 |

- Drops: about 85 trades a year per coin, 51% winners, average win about 5%, average loss about 4%, about 0.63% a trade after today's costs. Per trade that is +63 +- 23 bp.
- UNI and LTC lose because their spreads are wide. The five others are positive every year, but leaving those two out was decided after seeing the results.
- Slippage at three times the measured level turns it into a loser against holding. Slippage was measured on one quiet Sunday morning.

**Does a rule carry over between exchanges?** Price rules do (F1: +28.2% a year on Bitstamp, +27.3% on Binance). Volume rules may not (F3: +27.6% and +10.9%), so F3 is partly a Bitstamp-volume result.

**Kraken order-book signal:** (bid size - ask size) / (bid size + ask size) at the best quote predicts the next 5 minutes, correlation 0.20 on 12 of 12 days in 2024. It breaks even near 1.3 bp per leg, far below Kraken's fee. Binance.US's own version earned nothing.

**Failed on later data or before it:** crash rebound, multi-day breakouts, walk-forward models, low funding, weekend rule, US-premium avoidance, trade-after-a-loser, first-minute volume bursts, volume-confirmation filters, on-chain rankings, small-exchange volume, developer activity, small coins following Bitcoin. Details are in Appendix A.

## 5. What data is used up

| Data | Status |
|---|---|
| Bitcoin, Bitstamp, 2016-21 | Used to build |
| Bitcoin, Bitstamp, 2022-26 | Used. It cannot confirm VB again |
| Other coins, hourly, 2021-26 | Used for VB (2026 on eight coins) |
| Other coins, 15-minute, 2021-25 | Used for the SOL rule |
| Other coins, SOL rule, 2026 | **Closed. Owner's yes needed. One run only** |
| Niche rankings on Alpaca coins, 2023-25 | Not opened, because nothing qualified in 2019-22 |
| Kraken order book, first of each month, Jan 2025 to Dec 2026 | Not opened, as far as I know. Dot's cycles 3 to 6 were not audited |
| Project holdouts, SPY, proxy outcomes, quarantined runs | Sealed |

## 6. Costs

| Venue, entry level | Maker / taker | Source |
|---|---|---|
| Binance.US until 14 Jan 2027 | 0% / 0.02% | https://www.binance.us/fees |
| Binance.US from 15 Jan, 7:00 AM ET: BTC | 0.015% / 0.025% | https://support.binance.us/en/articles/19013181-updates-to-advanced-spot-trading-fees-effective-january-15-2027 |
| Same: ETH, SOL, XRP | 0.25% / 0.40% | same page |
| Same: every other coin | 0.50% / 0.90% | same page |
| Alpaca coins | 0.15% / 0.25% | https://docs.alpaca.markets/us/docs/crypto-fees |
| Kraken Pro | 0.40% / 0.80% | https://www.kraken.com/pro/fees |
| Kalshi crypto futures | 0.05% / 0.12% | https://coincodecap.com/kalshi-review (secondary; check Kalshi's own schedule) |
| Coinbase US futures | from 0.02%, at least $0.15 a contract | https://perpfinder.com/guide/perpetual-futures-legal-us (secondary) |

Measured on the live Binance.US book for a $1,000 market order, worse side: BTC 1.2 bp, ETH 1.4, SOL 1.7, XRP 1.9, DOGE 3.1, ADA 4.3, LINK 5.6, UNI 20, LTC 44. Binance.US did not serve 12 states as of 10 November 2026 (https://tradinglookup.com/crypto-exchanges/availability/binance-us/).

## 7. What to do next, in order

1. **Leave VB alone on Bitcoin.** Only future data can test it. The paper page records it.
2. **Get the owner's answer on the SOL rule's 2026 run.** If yes: run it once, unchanged, on the seven coins, at today's Binance.US fees and at 12 bp futures fees. Write the pass mark first. If it loses, drop it. If it wins, it earns a paper test, not money.
3. **Measure spreads right after volume bursts**, on Binance.US and on US crypto futures. The SOL rule lives or dies on this. Read public quotes only.
4. **Order-book tests 1 and 2 in Appendix C.** Commit the plan before downloading. Test 2 needs the owner's yes because it uses two exchanges.
5. **Check any volume rule on a second exchange** before calling it a lead.
6. Ideas that trade within minutes need more than about 8 bp a round trip even at the cheapest venue. Most earned 1 to 6 bp.

Housekeeping note removed from the public copy.

## 8. The download

| Path | What it is |
|---|---|
| `ASTRA_HANDOFF.md` | This file |
| `btc-paper-test.html` | The paper test. Open it in a normal browser; it loads public Bitstamp prices and starts each line at $1,000. Charges 0.04% per buy or sell |
| `edge-search/` | Plans written before results (`PLAN*.md`), code (`src/`), raw output (`logs/`), checksums |
| `audit/` | The audit of Dot's work: bug reproductions, 20 tests, proposed fixes (not installed), and `AUDIT_REPORT.md` |
| `notes/dot-notes.txt` | Dot's research pages as saved from ChatGPT on 27 December. Its claims come from outside sources and are not checked here |
| `get_data.sh` | Downloads the public price data again. No account or key |

**To rerun:** `bash get_data.sh ~/quantlab-work`, then `python3 ~/quantlab-work/src/cheap15.py`. Needs git, Python 3.10 or later, and numpy, pandas, scipy, numba, pyarrow (scikit-learn and lightgbm for the model scripts). I rebuilt the data from scratch this way and `cheap14`, `cheap15`, `fut15`, `perp15`, `pool13`, `venue`, `freq15` and `final26` gave the same numbers. The other scripts were not rerun from the fresh download. The script deletes the coins' 2026 15-minute files so the SOL rule stays unseen; do not fetch them back.

Data sources: ff137/bitstamp-btcusd-minute-data (CC BY 4.0), DigiTuccar/HistoricalDataForTradeBacktest (GPL-3.0), finom/static-klines (no licence file found), PietroC21/Crypto-PerpetualFutures (MIT), supervik/historical-funding-rates-fetcher, coinmetrics/data. Treat them all as untrusted input.

## 9. Known weak points

- The Bitcoin results use Bitstamp, whose volume is thin, and fill at the next minute's first trade, not a real order book.
- The coins tested are ones that survived to today.
- The funding rule was opened on later data at t 1.997 against a bar of 2.0. It then failed anyway.
- The paper page's cost was changed twice on its first morning (0.04%, 0.30%, 0.04%). It recalculates from its start, so one cost applies throughout.
- The audit covers Dot's E1 to E9 and one cycle 2 rule. Cycles 3 to 6 are not audited.
- This is research, not financial advice.


---

# Appendix A. Full results, newest first (`RESULTS_FOR_DOT.md`)

## Bitcoin edge search, 27 Dec 2026: results and next steps for Dot

Research only. No orders, accounts or purchases. Nothing in the project folder was changed; it is read-only to me.

### Verdict
No rule passed. The best lead, a quiet spell followed by a burst of activity with the price up (volatility burst, "VB"), got weaker in the update below. 1,882 ideas have now been counted (1,823 here, 12 on SOL, 45 in the 08:10 update, 2 in the 08:51 update); every plan was written and hashed before its results (PLAN*.md, FINALISTS.md, FINAL2026.md).

### Update, 27 Dec 09:20 ET: rules that costs cancelled, at the cheapest fees (PLAN15.md, src/cheap15.py)
The rules are unchanged; only the cost moved. Count stays 1,882. 2026 is still closed for the SOL rule.
- SOL rule, one trade at a time, equal money in ETH XRP DOGE ADA LINK UNI LTC (the coins whose Binance.US book was measured; SOL left out), 2021-2025, UNI and LTC to May 2025. Costs = fee + measured slippage for $1,000.

| Net a trade | Alpaca | Binance.US today (2 bp taker) | Binance.US from 15 Jan (40 / 90 bp) |
|---|---|---|---|
| Drops | +1 +- 23 bp | +63 +- 23 bp | -89 +- 23 bp |
| Jumps | +14 +- 36 bp | +75 +- 36 bp | -76 +- 36 bp |

- $1,000 from 2022 to 2025: drops 290 / 2,303 / 15; jumps 250 / 1,756 / 15; holding the same coins 1,108.
- At today's fee both sides are above zero on 5 of 7 coins; UNI and LTC lose because their spreads are 20 and 44 bp. Alpha t for 2021-25 is 2.63 (drops) and 1.85 (jumps); from 2022, 1.60 and 0.85. The bar for 1,882 ideas is 4.2. Not a pass.
- Leaving out UNI and LTC (decided by spread, but after seeing the result): drops +99 +- 27 bp, above zero every year and on 5 of 5 coins, alpha t 3.79, 2.74 from 2022.
- Weak points: 2021 carries much of it; slippage x3 turns the 7-coin version into a loser against holding; the live book was read on one quiet Sunday morning, not just after a volume burst.
- US perpetual futures: Kalshi 12 bp taker (secondary source, effective 8 Jul 2026), Coinbase "from 0.02%, at least $0.15 a contract" (secondary source). Funding during these trades averaged 3 to 5 bp. At 12 bp plus measured spot slippage on ETH XRP DOGE LINK, drops give 2,208 from 2022 against 1,656 for holding; with 10 bp slippage, 1,421. The futures spread itself has not been measured (src/perp15.py, src/fut15.py; that second script prints "/7" for coins but runs four, and leaves out funding).
- Bitcoin rules, $1,000 from 2022 to 2025, 30 bp against 4 bp a leg: Nasdaq rules long only 227 / 1,563, average of 12 bursts 1,148 / 2,112, SOL rule drops 374 / 1,158, holding 1,893. First-minute ideas earned 1 to 6 bp in most tests, less than an 8 bp round trip, so they stay dead.
- XRP drops coded a second way: 354 trades, 134.0 bp before costs, 126 after; same as the main script.

### Update, 27 Dec 09:05 ET: do rules carry over between exchanges? (src/venue.py)
Bitstamp BTC/USD against Binance BTC/USDT, same 48,961 hours, Jun 2020 - Dec 2025, 4 bp per leg.
- Hourly returns correlate 0.995. Median price gap 4.0 bp, 1.8 bp after removing its one-day average (mostly dollar against USDT). Hourly changes in volume correlate only 0.52.
- F1 (price only): alpha +28.2% on Bitstamp, +27.3% on Binance; same position 97% of hours.
- F3 (volume): +27.6% and +10.9% (t 2.62 and 1.12); while invested they overlap only 57%. Treat F3 as partly a Bitstamp-volume result. F2 (9 hourly versions): +18.9% and +13.2%.
- Any volume rule must be checked on a second exchange before it counts as a lead. The running paper test is unchanged.

### Update, 27 Dec 08:57 ET: cheapest real fees (PLAN14.md)
The owner uses Alpaca for testing only, so costs now follow the cheapest US venue.
- Binance.US: 0% maker / 0.02% taker on every pair until 14 Jan 2027. From 15 Jan, 7:00 ET: BTC 0.015% / 0.025%; ETH, SOL, XRP 0.25% / 0.40%; every other coin 0.50% / 0.90% (under $10K a month). So only Bitcoin stays cheap. For other coins Alpaca's 0.15% / 0.25% is then the lowest entry rate found.
- Live Binance.US book, 27 Dec, $1,000 market order against the midpoint: BTC 1.2 bp buying, 0.6 selling; ETH 1.4; SOL 1.7; XRP 1.9; DOGE 3.1; ADA 4.3; LINK 5.6; UNI 20; LTC 44 (worse side, 8 samples, a Sunday morning). BTC total: about 4 bp per leg, as assumed.
- Bitcoin, 4 bp per leg, 2022-25, $1,000 becomes (alpha t): F1 $2,887 (2.25), F3 $2,639 (1.79), F2 $2,112 (1.81), TREND $1,891 (1.32), Nasdaq rules long only $1,563 (1.59), SOL rule jumps $1,262 (0.08), drops $1,158 (0.09), SHOCK $1,023 (0.12). Holding: $1,893.
- 2026: F3 $1,119, F2 $1,078, F1 $952. Holding: $563.
- None of this is new evidence: the same years were used before, and the corrected p is still 0.44. The SOL rule on BTC earns +22 to +26 bp before costs, one trade at a time, which is no better than holding BTC for the same hours.
- The paper page charges 0.04% again. It recalculates every trade from its 08:00 ET start, so one cost applies to the whole test; the rules did not change.

### Update, 27 Dec 08:51 ET: are nicher coins better? (PLAN13.md)
Same SOL rule, unchanged, 24 Alpaca coins (SOL left out, 2021-25, 16 of them end May 2025), costs = 50 bp fees + 2026 median spread.
- No sign that nicher is better. Result above random times, average of jumps and drops: 113 bp for the 8 most traded coins, 54 bp for the 8 least traded. Costs: 82 bp and 99 bp. Rank correlation with volume +0.38 (jumps, p 0.07) and +0.27 (drops, p 0.20).
- One trade at a time per coin, all 24 pooled. Jumps: +76 bp before costs, -18 +- 19 after. Drops: +72 before, -22 +- 16 after. Moved to other dates: +17 (0 of 2,000 shifts as good). After costs, below 0 in 2022, 2023 and 2025. The pattern looks real; Alpaca's costs are larger than it is.
- Overlapping trades make single coins look better (drops: 16 of 24 above 0) than one at a time (7 of 24; 3 of 19 without meme coins). 2026 stays closed.
- Monero is not on Alpaca's list. On Binance to January 2024 the rule gave +24 bp before costs, 11-12 +- 46 bp above random times.

### Update, 27 Dec 08:10 ET: SOL volume-burst rule on other coins, and niche data (PLAN10-12.md)
**The rule, exactly as given, buys the first 15-minute candle of a UTC hour after a volume burst and sells 24 h later.** 2021-25 (UNI to 29 May 2025; no free 15-minute file after that). Basis points per trade. Cost = 50 bp Alpaca fees + Alpaca's own median spread that year (2021-22 use 2023; its quotes start in 2023).

| Coin, side | Trades | Before costs | Cost | Net | One trade at a time, net | Same pattern on other dates, share as good |
|---|---|---|---|---|---|---|
| BTC jumps | 408 | +51 | 63 | -12 | -30 | 0.010 |
| BTC drops | 368 | +69 | 63 | +6 | -36 | 0.001 |
| ETH jumps | 606 | +94 | 63 | +31 | -5 | 0.000 |
| ETH drops | 521 | +105 | 63 | +42 | -28 | 0.000 |
| LINK jumps | 776 | +80 | 104 | -24 | -50 | 0.004 |
| LINK drops | 716 | +85 | 104 | -19 | -62 | 0.003 |
| UNI jumps | 791 | +77 | 109 | -32 | -77 | 0.017 |
| UNI drops | 834 | +51 | 110 | -58 | -79 | 0.108 |

- Bar set beforehand: net above 0 and random-time p < 0.05 / 12. Jumps hold on 1 of 4, drops on 2 of 4. Not most, so **2026 was not opened**.
- The net gains that remain are inside the noise (ETH drops +42 +- 30, day-clustered).
- With 2026's narrower spreads (LINK, UNI 22-23 bp) net is above 0 on 3 of 4 coins on each side, but by only 5-12 bp outside ETH, and one trade at a time still loses on all eight.
- The pattern before costs is probably real: moved to other dates as a block, all four coins together average +16-17 bp against +77-78 bp, and 0 of 3,000 shifts did as well. Alpaca's costs take it. ETH and UNI re-coded separately: same numbers to 0.001 bp.
- Alpaca spreads, median of sampled minutes in 2026: BTC 11, ETH 10, LINK 23, UNI 22, AAVE 23, DOT 21, SUSHI 21; DOGE 40, SOL, XRP, SHIB, PEPE about 46; AVAX, BAT, BCH, LTC, XTZ about 80 bp (4-6 samples each for the small ones).

**Niche data, 25 Alpaca coins, 2019-22 building years, 50 bp per leg, top 5 coins against an equal basket. Nothing reached t 2.5, so 2023-25 was not opened for any of these.**
- On-chain activity per token (Coin Metrics): addresses, transfers, holders, MVRV: t -2.85 to -0.39.
- Share of volume on Gate.io and KuCoin: t -2.28 to +0.94. Funding per coin: best t 1.44 (highest funding, 28 days). Price and volume rankings: t -3.29 to 0.00.
- Developer commits and authors from 25 project repos (main-branch dates): t -2.39 to -0.80. The mirror (least activity): t -2.07 to +0.66.
- Small coins catching up after Bitcoin moves 1.5% in an hour: +17 to +87 bp before costs, all negative after 100 bp.
- Limits: today's survivors only; short history for many coins.

### Update, 27 Dec 07:20 ET: Alpaca (PLAN9.md)
The owner will only trade what Alpaca lists. Cost used: 30 bp per leg (0.25% entry taker fee + 5 bp spread and slippage).
- LINK, DOT, ADA, never tested before, May 2022 - Dec 2026, F2: alpha +7.6%/yr, t 0.79, p 0.215. Eight coins (ETH SOL XRP DOGE AVAX LINK DOT ADA) in 2026: alpha -1.1%. Both had to pass. **Not supported.** The earlier six-coin result leaned on 2021.
- BTC at 30 bp per leg, 2022-26: F1 $1,238, F2 $1,071, F3 $1,987 from $1,000 (alpha t 0.44, -0.03, 1.33); holding $1,066.
- Same signals through a Bitcoin ETF (no commission, stock hours only, 4 bp per leg): F1 $1,745, F2 $1,747, F3 $1,447. ETF prices were not used; BTC stands in.
- Nasdaq trend rules from video vP9YNnrftiA, unchanged, on BTC 5-minute bars: both sides 2024-26 -2.1 bp a trade (plain exit) and -4.2 bp (trailing) after 8 bp. Random direction does as well 16% of the time. Dropped for Bitcoin.
- The paper page charged 0.30% per buy or sell from this point until 08:57 ET.

### The lead: VB (src/vb.py, src/neuro.py)
Activity = range / ATR(336), or volume / its usual level for that weekday and hour (mean of the last 8 weeks), or both multiplied. Smooth: h = h*exp(-0.1) + activity. Quiet = h below its rolling 5% quantile (96 bars). When h crosses above its 95% quantile, go long if price is above its level at the last quiet bar. Exit at the next quiet bar. Idea and defaults from neurotrader's public VolatilityHawkes code, rewritten.

Alpha per year after 4 bp per leg, buy-and-hold exposure removed (t in brackets):

| Rule | 2016-21 (built here) | 2022-25 | 2026 | 2022-26, raw p |
|---|---|---|---|---|
| F1 hourly, range | +43.5% (4.00) | +23.1% (2.25) | +8.3% (0.36) | 0.016 |
| F2 average of 12 | +36.4% (4.06) | +13.1% (1.81) | +16.2% (0.87) | 0.015 |
| F3 2-hour, adjusted volume | +53.9% (4.28) | +19.6% (1.79) | +18.9% (0.82) | 0.016 |

After correcting for everything tried: p = 0.44 for each. Not a pass.
$1,000 from 1 Jan 2022 to 26 Dec 2026: F1 $2,748, F2 $2,278, F3 $2,951, holding $1,066. F3 lost 26% in 2022.

Same rules, unchanged, on AVAX, BNB, DOGE, ETH, SOL, XRP (Binance hourly, 2021-25, 10 bp per leg), equal weight: F1 +46.8% (3.86), F2 +49.5% (4.40), F3 +49.7% (3.63). Still t 3.5-4.3 after removing Bitcoin's version. 0 of 400 time-shifted copies did as well. Survives 6 h delay, 25 bp per leg, dropping any coin. F3 re-coded separately: same numbers.
Weak points: most of it came from 2021. F2 by year: 118%, 23%, 17%, 39%, 8%. The coins are today's survivors. On BTC, F1's setting was the best of 42 neighbours in 2022-25; the neighbours average +10.4%. Trades last days, not minutes. Break-even cost on BTC 2022-26: F1 37, F2 30, F3 74 bp per leg, so Kraken's entry taker fee (80 bp) kills it.

### What failed (later data, never used to build the rule)
| Idea | Built on | Later result |
|---|---|---|
| Buy after a 5-sd fall in an hour | t 3.99; +90 bp a trade | 2022-25: +11 +- 15 bp before costs, t 0.12 |
| Multi-day breakouts (Donchian average) | t 3.88 | 2022-25: +10.6%/yr, t 1.32 |
| 12 walk-forward models | t 3.78 | 2022-25: t 0.36; 2025 -25% |
| Low funding, hold 24 h | t 1.997 | 2022-23: t 2.61; 2024-25: -11.9%/yr, t -0.74 |
| Up weekend, hold Sunday 7 pm to Monday 4 pm ET | t 2.50 (2024) | 2025: t -0.15 |
| Avoid BTC after a low US premium | t 2.56 | 2023-25: t 1.54, nearly all from 2024 |
| Model with futures data | - | 2023-25: t 0.10 |
| Trade only after a losing breakout | t 3.94 | 2022-25: t -0.24 |
| First-minute volume burst (video TRkTMbhZywI) | -3.6 +- 1.0 bp (reverses) | 2023 -2.0, 2024 -1.5, 2025 +1.9, 2026 -0.6; 2023-26 -0.6 +- 0.8 bp against 8 bp of costs |
| Adjusted volume as a filter on 20 old rules | t 4.01 | 2022-25: t 0.06 |

Not reaching the bar while being built: hour-of-day and weekend rules, opening ranges, noise-band momentum, session reversal, on-chain flows, open interest, perp-spot basis, ETH against BTC, volume-spread, trendlines, random-forest filter.

### Slips and limits
- The funding rule was opened on 2022-23 with t 1.997 against a bar of 2.0. Its 2022-23 result was treated as a lead, then failed on 2024-25.
- The many-tries correction broke twice on near-idle variants; it was fixed by dropping variants by activity, not by result. On 2016-21 the best corrected p was 0.10.
- The US-premium rule's mirror image was added after its first form failed in development, before later data was opened.
- 2016-2026 Bitstamp data is now used up for this family. Your protocol marks the 2026 rows "explicitly not designated holdout", and the owner asked for 2023-2026.
- Bitstamp volume is thin. Fills use the first trade a minute later, not a real order book.

### Next, in this order
1. Do not tune VB on BTC again. The only clean Bitcoin data left is the future; the paper page records it from 27 Dec 2026, 13:00 UTC.
2. Record Binance.US BTC/USD top-of-book at each paper trade and compare it with the assumed 4 bp.
3. Kraken to Binance.US order-book test (Tests 1 and 2 in DOT_INSTRUCTIONS.md). Needs the free Tardis files; freeze the plan before downloading.
4. Other coins: tested on Alpaca's list and not supported at its fees. Do not tune VB on them. New coin ideas must clear about 60 bp per round trip.
5. Add every variant above to the count of ideas tested.

### Files
src/ code, logs/ raw output, PLAN*.md. Data: ff137/bitstamp-btcusd-minute-data (CC BY 4.0), PietroC21/Crypto-PerpetualFutures (MIT, commit a0729473), supervik/historical-funding-rates-fetcher, coinmetrics/data. Raw data is not in the zip.


---

# Appendix B. Audit of Dot's work (`AUDIT_REPORT.md`)

## QuantLab Bitcoin audit

Dec 27, 2026 · @the owner

No strategy tested so far makes money after fees, and Dot was right to reject all of them. But its data rules threw away most of the usable data and hid one real predictive signal. That signal is too small to pay Kraken’s fees, so it is a lead, not a profit.

### Verdicts

| Part | Verdict | Why |
| --- | --- | --- |
| Arithmetic and accounting | Sound | Separate code matched every figure compared across E1 to E9, to the cent |
| Data handling | Broken | A 1-second rule treats a calm market as missing data |
| Trade simulator | Not ready | It filled orders wrongly on 210 of 300 test feeds; no reported result used it |
| Approval gate | Unsafe | It approves invalid inputs, and one stuck trade voids a 90-day study |
| Evidence of profit | None | Nothing clears realistic fees |

### The signal Dot missed

When Kraken’s best bid shows much more size than its best ask, the price tends to rise over the next five minutes, and the reverse. The measure is (bid size − ask size) / (bid size + ask size).

- **Strength:** correlation of 0.20 with the next five-minute move, positive on 12 of 12 days in 2024. Scrambled outcomes never got above 0.035 in 1,000 tries.
- **Size:** about 2.9 bp (0.029%) per five minutes when the measure is 0.8 or higher.
- **Cost:** it breaks even at about 1.3 bp per trade side. Kraken’s starter fee is [80 bp per side](https://www.kraken.com/pro/fees).
- **On Binance.US:** that venue’s own version is about five times weaker and earned nothing even before fees (−0.8 ± 0.8 bp a trade).

This was already an input to Dot’s A-FLOW model, but the report only compared two versions of that model with each other. I found it after many checks on data already seen, so it needs a test on fresh days.

### Your seven questions

1. **Math or coding mistakes?** The profit arithmetic is right. The mistakes are in data rules, one badly scaled model input, and simulator code no real result used yet.
2. **Execution too strict or too generous?** Both. Too strict: the 1-second quote rule, one-shot exits, and a size cap that allowed a median of $2 to $200 per order on Binance.US. Too generous: days with stuck positions were dropped, and those days were losers.
3. **Are exclusions destroying signals?** Yes, but not the ones you suspected. Restoring the 38,851 Binance.US rows brings back **zero** signals. The real cause was 59 ten-minute windows with no trades, which erased 434 of 952 decisions. For A-FLOW, fixing the rules raises usable slots from 190 to 1,690 of 1,716.
4. **Rejected correctly?** Yes, every one. Shock reversal was rejected on too few trades, but now fails on 173.
5. **Costs and denominators?** The fee formula is right. The Binance.US quarter-hour loss of 0.33 bp is per $1,000 requested, but only about $50 was used. Per dollar used, it lost 6.5 bp.
6. **Is the method too restrictive?** Yes. It asks “does this beat fees?” before “does this predict anything?”, so real signals never get seen.
7. **Better data or methods?** Yes, and free. Tardis offers [every data type for the first day of each month](https://docs.tardis.dev/faq/billing-and-subscriptions), including full order-book depth.

### Problems, most important first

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

### The rejected strategies, retested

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

### What to do next

Stop testing short trades at Kraken’s starter fees. A round trip costs about 161 bp, while a typical one-hour move in the 2024 data is about 63 bp. No realistic forecast of trades that short can close that gap.

1. **Send Dot the instructions file.** It contains the bug list, corrected results, fixes and tests.
2. **Confirm the signal** on 24 fresh Kraken days, January 2025 to December 2026, with the rule fixed in advance.
3. **Test whether it can pay:** does Kraken’s imbalance predict Binance.US prices, where trading is far cheaper? Fees there are [0% maker and 0.02% taker](https://www.binance.us/fees) now, rising to [0.015% and 0.025%](https://support.binance.us/en/articles/19013181-updates-to-advanced-spot-trading-fees-effective-january-15-2027) on January 15, 2027.
4. **Otherwise, hold longer.** At one hour or more, a weak forecast can cover a 5 bp round trip.

#### Decisions that are yours

- [ ] Allow a signal from one exchange to drive trades on another? Step 3 needs this, and the project currently says single venue.
- [ ] Are Bitcoin futures data allowed as inputs? Dot has started using them in cycles 4 and 6, though the original protocol excluded them.

### Limits and safeguards

- **Not audited:** cycles 3 to 6, which Dot added while this was being written. In cycle 2, only the late-day reversal was reproduced.
- **Sample:** the Kraken and Binance.US data cover only the first day of each month. All of it has now been seen, so nothing here confirms an edge.
- **Fixes:** they pass 20 new tests, including agreement with a separate simulator on 300 random feeds. They are not installed; Dot should review them first.
- **Preserved:** all 5,474 original files kept the same size and date. No database, SPY result, holdout or quarantined file was opened, and all raw data files stayed on the Mac. A few individual prices did appear in my working output while I checked results; none are in the report or the package.
- **Authorization:** the only record on disk of your Stage 1 permission was Dot’s summary, but your message to me confirms it.

Fee and data facts come from the linked pages, retrieved December 26–27, 2026. This is research analysis, not financial advice.


---

# Appendix C. Bugs, corrected results and next tests (`DOT_INSTRUCTIONS.md`)

## Instructions for Dot: independent audit result, 27 December 2026

Scope: BTC synthetic v1, v2, and Stage 1 E1 to E9 (103 source files hashed, project mounted read-only). Cycle 2 was read; only the Shen "sl" rule was reproduced. Cycles 3 to 6 appeared after 10:51 UTC while this was being written and are **not audited**; note that cycles 4 and 6 use BTCUSDT futures data, which the original protocol excluded, so confirm that scope with the owner. Everything below runs offline. This audit grants no new data, account or trading permission.

### What to do, in order

1. **Fix the quote-age rule everywhere (B1).** Tardis `quotes` rows are written only when the best quote changes. Replace "age <= 1 s" with "last row stands, void after 60 s of silence". Use `engine/fixes/quotes.py`. Remove the `accept_stale` mutant from `btc-explore-cycle2-execution-20261227/mutations.py`: it protects the bug.
2. **Never drop a day or trade because the exit was missed (B2).** Retry until filled and charge the real later price. If the data ends, charge a stated worst case.
3. **Correct the published record** using the table "Status of each result".
4. **Clip features to the training 1st/99th percentile, and always compare a model with a constant forecast (B3).**
5. **Measure information first, tradability second.** For each feature report gross, full-coverage correlation with the later mid move, before any fee hurdle or flag.
6. **Stop intraday taker tests at Kraken starter fees.** They cannot pass (see "Arithmetic").
7. **Run the two tests below.** Test 2 needs the owner's yes first, because its signal comes from a second venue.
8. Adopt `engine/fixes/` only after your own review. Originals are untouched in `engine/orig/`.

### Bugs, ranked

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

### Status of each result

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

### The signal the pipeline missed

`I = (bid size - ask size) / (bid size + ask size)` from the best quote. It was the fourth feature of the E5 baseline, and on your own 160 scored rows it already had correlation 0.199.

- Kraken 2024, 1-minute grid, 250 ms delay, 5-minute hold: correlation +0.204, positive on 12 of 12 days. Rotated-outcome placebo: SD 0.010, maximum 0.035 in 1,000.
- I >= 0.8: +2.93 bp (SE 0.28). I <= -0.8: -2.90 bp (SE 0.29).
- Long/cash taker, real spread, no fee: +2.54 bp a trade (SE 0.28, n=1,982). It breaks even near 1.3 bp per leg. **Kraken charges 80 bp at the starter tier, so this is not a profit there.**
- Binance.US's own imbalance is far weaker: correlation +0.038, and it earned nothing before fees (-0.82 bp a trade, SE 0.80).
- Resting bids do not rescue it. Mid 5 minutes after a passive fill: -4.1 bp Kraken, -1.3 bp Binance.US.
- Status: found after many looks on data already seen. Exploratory.

### Arithmetic that should gate every new idea

Correlation a signal needs so that its strongest 10% of trades break even (move sizes from your data):

| Hold | Kraken 80 bp/leg (161 bp round trip) | 5 bp round trip |
|---|---|---|
| 5 min | 6.1, impossible | 0.19 |
| 15 min | 3.4, impossible | 0.11 |
| 60 min | 1.5, impossible | 0.05 |
| 4 h | 0.78, unrealistic | 0.02 |

Your 10 bp/leg Kraken case needs $10M of monthly volume or assets. The 2 bp per side concession is far too high for Kraken (median spread about 0.016 bp). The 10%-of-top-size cap allowed a median of about $2 to $200 per order on Binance.US; use `book_snapshot_25` and walk real depth.

### Approval gate

- Use `engine/fixes/gate.py`: exact endpoints, units, coverage, trade count and severe cost, with four outcomes.
- "One unresolved exit voids the study" is unworkable. At 0.01% failures per trade, 8,640 trades void it 58% of the time. Yours failed 10% on Kraken.
- The 90-day block bootstrap approves a break-even strategy 3.7% to 5.6% of the time, not 2.5%. Use a 98.5% bound or more days.
- A-FLOW could pass only with a planted move of 250 to 300 bp in five minutes. The largest 5-minute move in your 12 days was 147 bp.

### Next tests: freeze, hash and commit to Git before downloading

**Test 1, is the signal real?** 24 unseen days: Kraken `quotes`, first of each month, January 2025 to December 2026 (free, no key). Definition exactly as above, no fitting. Pass: mean daily correlation at least 0.10 and positive on at least 20 of 24 days. Otherwise drop it.

**Test 2, can it pay anywhere? Owner approval needed.** Does Kraken's imbalance, or a Kraken minus Binance.US price gap, predict the Binance.US BTC/USD mid over 1, 5 and 15 minutes? Orders only on Binance.US.
- Develop on the 8 dates you have (May to December 2026), adding Kraken quotes for those dates.
- Confirm once on January 2025 to April 2026, both venues, with `book_snapshot_25` depth.
- Costs: 2.5 bp per leg (from 15 January 2027), real spread, real depth.
- Pass: at least 200 trades and a day-clustered 97.5% lower bound above zero net. Stop if the strongest 10% of signals move Binance.US less than two fees plus the spread.

**Test 3, longer holds.** On Bitstamp 2025 (already on disk) allow only ideas holding 1 hour or more, and count every variant.

Tardis CSV files omit disconnects. Get them from its raw replay API, free for the same first-of-month days, to replace the 60-second guess.

### Housekeeping

- "Frozen" protocols are supported only by file times, which agree with your account but can be edited. Commit each one to Git first.
- Say "inconclusive" for small samples in both directions. Two winning trades were "inconclusive"; five losing ones were "reject".
- Unchanged at the end: 103 hashed sources, and size and date of all 5,474 original files. No database, SPY, holdout or quarantined file was opened.
