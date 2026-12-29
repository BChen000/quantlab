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

Left as is: the two bots still share one paper account, and prices for the scan are 15 minutes late. A race of a few seconds between the two bots is still possible if they are started at the same moment.
Line numbers in your audit refer to the version before this change. A second look is welcome.
