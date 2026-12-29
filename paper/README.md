# Paper test of the gross profit rule

Fake money only. The code knows only Alpaca's paper address and stops if the account is not a paper account.

## Start it
1. In Alpaca, switch to a **paper** account and create an API key there.
2. In this repo: **Settings → Secrets and variables → Actions → New repository secret**. Add `ALPACA_KEY` and `ALPACA_SECRET`. Never paste them anywhere else.
3. **Actions → Paper test → Run workflow** while the US market is open.

After that it runs by itself each weekday. Results are in `STATUS.md`.

## Stop it
Add an empty file called `STOP` in this folder. No new orders are sent while it is there.

## The rule (fixed 2026-12-28, do not tune)
- Stocks: US common stocks at $2 or more, trading $0.2M to $20M a day (60-day median), with about six months of history.
- Score: gross profit divided by total assets, from the latest quarterly or annual report.
- Rank inside each industry group (first two digits of the SEC industry code, at least 5 stocks).
- $10,000 of paper money, 40 stocks, equal size, at most 4 per industry group. Buy from the top fifth. Sell when a stock leaves the top 40% or can no longer be ranked.
- Change stocks every 63 trading days. Otherwise it only records the value.
- Market orders during the day. Market-on-close is avoided because Alpaca's paper version often fills those only partly.

## What this can and cannot show
- It shows whether orders fill and what they really cost.
- It cannot confirm the rule for years. The tested edge was about 4.5% a year after costs in 2012 to 2022, far smaller than normal ups and downs over a few months.
- The same 40-stock version fell 42% to 50% at its worst in the tests.
- Dividends are left out of both lines in `STATUS.md`.
- It does not test 2023 to 2026. It reads recent prices only to check price, volume and trading history, and never works out how the rule did before the start day.

The bot rebuilds `companies.csv` from SEC company reports every three weeks or so. SEC only answers scripts that give a contact email, so add one more secret, `SEC_CONTACT`, with an email address. It is sent only to SEC. If SEC can't be reached it keeps the old list, and it refuses to pick stocks from a list older than 100 days.

It ignores anything else in the account, such as crypto. It stops if the account is short of buying power.

Research, not financial advice.
