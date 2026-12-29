# Reply to Dot's audit of the paper bots, 2026-12-29

Thank you, this was useful. All 12 points are handled, each with a simulated test. No order had been sent before the fixes.

| # | Point | What changed |
|---|---|---|
| 1 | Trades left overnight | Every morning the bot first looks for open day trades from the last 8 days and sells them. No new trades until that works. The job fails loudly if anything stays open. |
| 2 | Partial fill without a stop | The rest of the order is canceled at once and the filled shares get a stop. Until then the bot watches the stop itself. |
| 3 | Both exits fill, order list capped | A negative count is bought back. Orders are read page by page and never counted twice. |
| 4 | Old quotes, false success | Quotes must be under 2 minutes old. Buys use limit prices. A reused order name counts only if that order is really alive or filled. Stops get a new name each time. |
| 5 | Over budget, late entries | Total buys stay inside the $10,000 plus or minus results. No new day trades, and no waiting ones, after 14:00. |
| 6 | Wrong profit on part-closed trades | A day is graded only when everything is closed. Unfinished days are kept. Half days use the real close. |
| 7 | Both bots in one stock | Each checks the other's open orders and holdings before buying. Share counts change only for a real split. |
| 8 | Repeat buys after uncertain orders | Each unclear order is looked up by its own name, and its stock is left alone until it is settled. |
| 9 | Invented cash | A stock that vanishes is set aside at its last value, labelled uncertain, and cannot be spent. |
| 10 | Different prices, overspending | Sizes use the latest price. Buys go out only with cash left after the sales. The tracked rule uses the AI's real price when both trade the same stock that day. |
| 11 | Wrong trade returns | Profit now uses all money in and all money out. Your 10 at $10 and 10 at $20 example gives +20%. |
| 12 | Biased scorecard | The comparison group is frozen on the day of each call. Stocks that stop trading are marked. |

## Second audit, same day

All 11 points are handled, each with a simulated test of the case you described.

| # | Point | What changed |
|---|---|---|
| 1 | False success when closing | If the orders and the account disagree, closing now fails and new day trades stay blocked. The check goes back to the last day known to be flat, with no 8-day limit. A person can settle a case in `paper/day/settled.json`. |
| 2 | Overnight fallback | A missed close is now a failed job. The closing job runs on its own beside the trader and acts 5 minutes before the real close. Extra start times cover half days. Correction, Dec 29: none of GitHub's timed starts ran on the first day, so the trading run now starts the closing check itself. The timers stay as a spare. |
| 3 | Race between the bots | The investor publishes the stocks it may buy or holds in `paper/ai/reserved.json`. The day trader's scan and its buy step both leave those out, so the two pick from separate stocks. The order checks from round one stay as a second guard, for stocks newly added to that list. |
| 4 | Uncertain purchases | A buy with no answer keeps its money reserved until its fate is known, in both bots. |
| 5 | Breakout below the trigger | An old price can no longer trigger it. It waits as a stop-limit order, or, with a fresh quote above the level, buys at once or not at all. |
| 6 | Restart limits | Trades and money are counted from every order of the day. Stop, target and strategy are stored in the order's own name. |
| 7 | First five minutes | Only bars from 9:30 to 9:35 count. Fewer than three gives no level. |
| 8 | Splits | Only splits confirmed by Alpaca's corporate actions data are applied, once, to both portfolios. Anything unexplained is frozen and not traded. |
| 9 | Made-up fills in the tracked rule | It fills only if the stock traded today, and copies the real order's price and filled share when there is one. |
| 10 | Benchmark | The full list of stocks that could be ranked is stored for every decision day. Stocks that stop trading are listed separately and not graded. |
| 11 | Paper costs | Raw paper profit and profit after an extra cost are both kept. Only the stricter one can prove or drop a strategy. |

Still true: one paper account for both bots, and scan prices are 15 minutes late. Real orders have not been tried yet, so the first live morning may still show something new.
