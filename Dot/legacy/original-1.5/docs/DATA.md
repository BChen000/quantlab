# Data

| Name in experiment files | What it is | Dates | Notes |
|---|---|---|---|
| `lean` SPY | Daily SPY prices and dividends from QuantConnect's open LEAN repository | 1998-01 to 2021-03 | Fixed version, always the same file |
| `yahoo` any symbol | Daily prices, dividends and splits from Yahoo's chart service | SPY from 1993 to now | Not an official API. Can change or stop without notice |
| `french_pinned` US | Monthly US market and Treasury bill returns, Kenneth R. French library, via the `datasets` project on GitHub | 1926-07 to 2026-10 | Fixed version |
| `french_latest` US | The same, newest version | 1926-07 to about 2 months ago | Revised from time to time |
| `bitstamp_pinned` BTCUSD | Daily Bitcoin prices built from Bitstamp minute prices, via the `ff137/bitstamp-btcusd-minute-data` project on GitHub | 2012-01 to 2026-12-24 | Fixed version. About 150 MB to download, a few hundred KB kept |
| `bitstamp_latest` BTCUSD | The same, newest version | 2012-01 to yesterday | Updated daily |
| `bitstamp_minutes_pinned` BTCUSD | The minutes themselves, same source and version | 2013-04 to 2026-12-24 | 7.2 million rows. About 150 MB to download, 128 MB kept |
| `bitstamp_minutes_latest` BTCUSD | The same, newest version | 2013-04 to yesterday | Updated daily |
| `industries_pinned` US12 | Monthly returns of 12 US industries, the market and Treasury bills, Kenneth R. French library, via the `linearmodels` project on GitHub | 1949-01 to 2017-03 | Fixed version. Value-weighted portfolios. Nobody can buy them, so tests on them are reference only |
| `fred` any series | Economic series from the St. Louis Fed | varies | Can be saved with `quantlab data`; no experiment uses it yet |

None of these needs a key or a payment. Stooq was dropped because it has required an API key since early 2026.

## When data is downloaded

Fixed sources are downloaded once and reused. Live sources (`yahoo`, `french_latest`, `bitstamp_latest`) are downloaded again each time an experiment is registered, and each month for forward tests. Every experiment keeps the exact files it used.

## Checks on every download

A download is refused if dates are out of order, prices are missing or not positive, or any exchange session is missing or extra. For Bitcoin, every calendar day and every minute must be there. Daily moves above 35% are reported as a warning.

## Cross-checks of the SPY file

`tools/crosscheck_data.py` compares it with two other sources.

- **Trading days:** all 5,849 sessions from 1998-01-02 to 2021-03-31 are there, with no extras.
- **Against an independent S&P 500 total return series:** 8.17% a year against 8.15%, daily correlation 0.985. The largest gap is 13 October 2008, when SPY itself moved more than the index.
- **Against the whole US market (French):** monthly correlation 0.989. The largest gap is February 2000, when small and technology stocks rose and large ones fell.

## Bitcoin

- A day runs from 00:00 to 24:00 UTC. The close is the 23:59 minute's last price. The "open" is the price at 00:05, five minutes after the signal is known, so an order at that price is possible.
- Minutes without a trade are filled by the source with the last price. Bitstamp was shut on 6 to 8 January 2015, and trading was thin before 2014.
- Checked against Binance daily bars (2018 to 2022) and Coin Metrics reference prices (2014 to 2026). The typical difference in the close is about 0.1%. The largest is 7%, in the January 2015 outage.
- **Minutes:** no minute is missing from April 2013 on. 9.8% have no trade and carry the last price with zero volume. No price moves without volume. Three minutes moved by more than 20%.
- The 128 MB minute file is not in the ZIP. It is downloaded the first time a run needs it, and refused if a single number differs from the one used here.
- The kept raw file holds the daily bars. The SHA-256 of both minute files is stored with it.

## Industry portfolios

819 months without a gap. The market column agrees with the French market series used elsewhere here to 0.01% a month on average. A regression of the market on the 12 industries over 36 months leaves about 0.05% to 0.12% a month, so the portfolios are value weighted and complete.

## Yahoo, checked by hand

On 25 December 2026 Yahoo's SPY history was opened in a browser and compared with what the reader expects. The layout matched. Its 8,535 days from 1993-01-29 to 2026-12-24 are exactly the days in the exchange calendar used here, and all 137 dividends fall on trading days. Yearly dividends agree with the saved LEAN file to within 0.04 dollars a share.

The Python download itself has not run against Yahoo or FRED, because the machine that built this cannot reach them. If a download fails on your Mac, the error says why and nothing is saved.

## Traps this avoids

- **Yahoo prices are already split-adjusted.** Applying the split again would double count it, so splits are recorded but not applied.
- **Yahoo's adjusted close changes after every dividend.** QuantLab stores unadjusted-for-dividend prices and builds total returns itself.
- **Today's bar is unfinished.** Yahoo's last row is dropped until 6 pm New York time.
- **Shiller's long S&P 500 file is not used.** Its monthly prices are averages of daily prices, which creates trends that nobody could trade.

Downloaded data stays out of Git. Check each source's terms before you publish any of it.
