# AI trading with fake money

**Website:** https://bchen000.github.io/quantlab/ shows every day, the growth, the strategies and the trades. The page is [index.html](../index.html) and reads the newest files from this folder.

Two bots trade small US stocks on an Alpaca **paper** account. They only know Alpaca's paper address and stop if the account is not a paper account.

- **AI day trader** (`day_trader.py`): buys small stocks with news and heavy volume, sells everything before the close. Results: [day/RESULTS.md](day/RESULTS.md). Reasons: [day/journal](day/journal).
- **AI investor** (`gp_paper.py`): holds about 40 small stocks with high gross profit, and uses AI to skip or sell ones with bad news. Results: [STATUS.md](STATUS.md). The plain rule without AI is tracked beside it and sends no orders.

An AI reads the news, argues with itself and picks. It also reviews its trades each evening. Its rulebook is [AI_GUIDE.md](AI_GUIDE.md). To stop everything, add an empty file called `STOP` to this folder.

---

## The gross profit rule behind the AI investor

Fake money only. The code knows only Alpaca's paper address and stops if the account is not a paper account.

## Start it
1. In Alpaca, switch to a **paper** account and create an API key there.
2. In this repo: **Settings → Secrets and variables → Actions → New repository secret**. Add `ALPACA_KEY` and `ALPACA_SECRET`. Never paste them anywhere else.
3. **Actions → Paper test → Run workflow** while the US market is open.

After that it runs by itself each weekday. Results are in `STATUS.md`.

## Stop it
See above.

## The rule (fixed 2026-12-29 before the first order, do not tune)
- Stocks: US common stocks at $2 or more, trading $0.2M to $20M a day (60-day median), with about six months of history.
- Score: gross profit divided by total assets, from the latest quarterly or annual report.
- Rank inside each industry group (first two digits of the SEC industry code, at least 5 stocks).
- $10,000 of paper money, 40 stocks, equal size, at most 4 per industry group. Buy from the top fifth. Sell when a stock leaves the top 40% or can no longer be ranked.
- Check every trading day and swap only what needs swapping. In the tests this meant about 70 to 100 trades a year, or one or two a week.
- Market orders during the day. Market-on-close is avoided because Alpaca's paper version often fills those only partly.

## What this can and cannot show
- It shows whether orders fill and what they really cost.
- It cannot confirm the rule for years. The tested edge was about 4.5% a year after costs in 2012 to 2022, far smaller than normal ups and downs over a few months.
- The same 40-stock version fell 42% to 50% at its worst in the tests.
- Dividends are left out of both lines in `STATUS.md`.
- It does not test 2023 to 2026. It reads recent prices only to check price, volume and trading history, and never works out how the rule did before the start day.

The bot rebuilds `companies.csv` from SEC company reports every trading day. SEC only answers scripts that give a contact email, so add one more secret, `SEC_CONTACT`, with an email address. It is sent only to SEC. If SEC can't be reached it keeps the old list, and it refuses to pick stocks from a list older than 100 days.

It ignores anything else in the account, such as crypto. It stops if the account is short of buying power.

It first checked every three months. The owner questioned that, so the same rule was run on 2012 to 2022 at four speeds (`Claude/niche-search/protocol/SPEED_CHECK.md`, decision fixed beforehand). Daily did best after costs. Growth a year, average of nine start days, only trades that were possible:

| Checked | 40 stocks | 300 stocks |
|---|---|---|
| Daily | 16.2% | 11.2% |
| Weekly | 14.9% | 10.8% |
| Monthly | 13.1% | 10.0% |
| Every three months | 13.1% | 9.8% |

The market rose a lot in those years, so most of that growth is not from the rule. Buying a day late cuts the 40-stock daily figure to 14.9%.

Research, not financial advice.
