# How orders are filled

An experiment uses the order engine when its file has a `liquidity` section. Older experiments keep the older engines, so their results do not change.

Version 1.5 changes two things after Codex's fourth audit: all orders of an account share one volume limit, and the target of an opening-range trade no longer uses an average price that is not known yet. These rules were written and tested on made-up prices before any new return was seen. They were not chosen by what they earn.

## One order, step by step

1. **The signal comes first.** The order starts `latency_bars` later: five minutes after midnight UTC for the daily Bitcoin rules, one minute after the signal for opening-range rules.
2. **Only minutes with real trades can fill it.** The data supplier repeats the last price in empty minutes and sets their volume to zero. Those minutes fill nothing.
3. **Each minute has one limit for the whole account.** It is `max_participation` (10%) of the smaller of two volumes: the average of the last 60 finished minutes, which is known in advance, and what really traded in that minute. Buying, stops, targets and forced sales use it up together, whichever order they belong to.
4. **The price** is the minute's average of open, high, low and close, made worse by half the spread and by market impact.
5. **What is left at the end of the window is cancelled.** A daily rule decides again the next day. If it still wants the same side, the order goes on and its impact continues from where it stopped.
6. **The fee** depends on what the account itself traded in the 30 days before.

With daily bars (SPY) the order must fill at the open and takes at most 1% of the average volume of the 30 days before. The day's own volume plays no part, because nobody knows it at the open. A daily file cannot show how much traded at the open.

## Market impact

The square-root law: buying `Q` moves the price by `Y * s * sqrt(Q / V)`, where `s` is daily volatility and `V` is daily volume, both from the 30 finished days before. Averaged over the order, the cost is two thirds of that. Splitting one order into many pieces costs the same in total, so the engine cannot be fooled by small slices.

`Y = 0.9` is the value Donier and Bonart measured on Bitcoin (arXiv 1412.4503, with a spread of 0.35 around it). Reports repeat every test with other values.

## Opening-range sessions

- The range is the first 15 minutes. Entries end at noon, and a session-end exit starts five minutes before the end, all in the session's own time zone.
- The buy order lasts `entry_wait` minutes (15), or until noon.

**Which orders exist before a minute starts**

| Order | Exists from | Until |
|---|---|---|
| Purchase | One minute after the signal, or the minute the price reaches it for a buy stop | Filled, time over, or the stop or target is reached |
| Stop | The same minute as the purchase | Everything is sold |
| Target | The minute after the first purchase | Everything is sold |
| Sale at the end of the session | Five minutes before the end | Everything is sold |

**What happens inside a minute**

The data has one line per minute, so the order of events inside it is unknown. One fixed order is used. It is the unfavourable one.

1. The purchase takes its share of the minute's limit first, at the minute's average price. If the minute already opens at or below the stop, nothing is bought.
2. If the minute reaches the stop, the rest of the purchase is cancelled. The stop sells with what is left of the limit, at the worst of the stop price, the minute's open and its average. What does not fit is sold in later minutes at their own averages.
3. Only if the stop was not reached, the target sells with what is left of the limit. It needs a price strictly above it, because a touch is not a fill. It sells only what was held before the minute began. The rest of the purchase is cancelled.

So a minute that reaches both the stop and the target counts as the stop. If the stop is reached before anything was bought, the order is cancelled.

**The target's price** is the average paid so far plus 1.5 times its distance to the stop. It moves when more is bought. Version 1.4 started the target only after the last purchase, which a trader cannot recognise while it happens.

**The check.** After every simulated path, for the strategy, the rivals, buy and hold and every variation, `engine/participation.py` adds up all fills of each minute from scratch and compares them with the limit. It shares no code with the engine that makes the fills. One minute above the limit stops the run.

### Comparing clock times

Two reports answer different questions:

- **Net comparison** (`clock_control`): the same rule buys at the same clock times on 199 sets of other days, with that day's own stop and target, the same volume limit and all costs.
- **Diagnostic** (`clock_price_diagnostic`): price change between the first and last minute of each trade against the same clock times elsewhere. It has no costs and no sizes, and its exit time was set by what happened after the entry. It tests nothing.

### Refilled accounts

An opening-range account starts every session with the same money. The yearly return, the growth line and the worst fall are an index made of its daily returns. They are not the money of one account. Reports give the dollars too: the total gain or loss, and the most new money that was needed to keep the account at its size.

## What every report now shows

| Section | Question |
|---|---|
| How the orders were filled | How many filled, how fast, and what fees, spread, impact and waiting cost |
| How much money can it hold? | Return at account sizes from small to very large |
| Does it hang on a few trades? | Return without the best 1, 5 and 10 trades, and without the worst. This shows concentration only: all other fills stay as they were |
| When did it earn its return? | Growth by trend, volatility and distance from the peak, each known the evening before |

The largest workable size is one of the sizes tried, under the assumed spread, impact and fees. It is not a measured capacity. It gives up at most 1 point of return a year against the smallest size, and at least half of its orders fill. If a rule earns less than cash even at the smallest size, no size is named.

Runs without a `liquidity` section get a size check: if any order is above 1% of the 30-day average volume, the run is marked reference only.

## Fees used for Bitcoin

0.40% a trade, 0.30% once the account has traded $10,000 in 30 days, 0.20% from $100,000. This is Bitstamp's price list from 21 October 2026 as reported by a third party, because Bitstamp's own page returned no text. Lower rates for larger volumes could not be verified, so 0.20% is the lowest used. Fees in earlier years were different.

## What it still cannot do

- The past does not react to the orders. Other traders might have moved away, or sold more.
- There is no free history of Bitcoin spreads or order books. The half spread of 0.05% is an assumption.
- Impact was measured on other people's orders and other years. For SPY the same 0.9 is used without having been measured there.
- Fees, exchange outages, withdrawal limits and the risk that an exchange fails are not modelled beyond what is written above.
- Taxes are ignored.

## How it was tested

- **By hand:** an empty minute, a partial fill, a minute that reaches both stop and target, a gap through the stop, a delay, fee tiers, impact, a full purchase followed by a stop in the same minute, a minute that is partly used up, a stop that waits through empty minutes, a target that moves with the average price.
- **Twice:** every engine has a second, slower version written separately. They must agree to one part in a billion on every run, or the run stops.
- **Against the old engine:** with all limits switched off, both give the same account to 14 digits.
- **Against the future:** prices and volumes after random moments are changed, half of them inside buying windows. No earlier fill may change. With the target rule of version 1.4 this check fails, as it should.
- **From the raw files:** `tools/independent_check_orders.py` uses only the Python standard library. It reads the raw minute files, rebuilds the signal, every order, fill, fee and the account, and compares them with the report.
- **With planted bugs:** 29 bugs were put into the new code one at a time. The tests catch all that change a result; three were missed at first and got new tests, and one was no bug at all. Version 1.5 added 17 more, for the shared limit, the target, the comparison of clock times and the new rules. Two were missed at first and got sharper tests.

This caught a real mistake before any result was seen: SPY's dividends were counted as price moves in the volatility estimate.

To repeat the raw check, put the two minute files in a folder and run it. The report names the files and their SHA-256.

```
python tools/independent_check_orders.py FOLDER R-0030
```
