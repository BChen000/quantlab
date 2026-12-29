# Holdout exposure record (2023-2026)
Written 2026-12-27 from memory of the session. No protected file was reopened to write it.

## Earlier today, before this task
1. Web searches during the CALM check returned some 2023-2026 CALM results and price reactions in their snippets.
2. A stopped niche-stock backtest had loaded daily prices for thousands of stocks through December 2026 from two public GitHub repositories. A few CALM rows were printed. The backtest was stopped before I saw any result.
None of it was used in any rule or score.

## What I did about it
- Cut the price data at 2022-12-31, then deleted the originals and everything built from them. The scoring code refuses any later price.
- Did not open QuantLab's holdout files, signing keys or any 2023-2026 result. Its folder stayed read-only.

## New contact with post-2022 information during this task
- SEC revenue files cannot be requested by date, so the full files loaded in the browser. Rows filed after 2022-12-31 were dropped in the page before anything was shown or saved.
- SEC filing lists were handled the same way.
- SEC's current ticker list was used to look up company numbers. It shows who is still listed today; PCRX was not on it.
- One Texas query showed the first and last month on record for the dataset and for two Austin venues, with row counts. No amounts after 2022 were requested.
- Texas permit holders were matched partly by today's mailing address.
- FDA's posting-date list also showed 2023-2025 posting dates.
- A public oil and gas price file runs past 2022. A script read past those rows; none was shown or used.
- Cycle 5 matched companies through SEC's current ticker list, so the event lists show which companies were still listed in December 2026. That is information about survival after 2022.
- DoltHub queries were limited to dates through 2022-12-30.
- SEC insider files after 2022Q4 were not opened.
No stock return, revenue figure or signal value after 2022 was displayed.

## Cycle 6
- The DoltHub database was copied whole, so 2023-2026 prices were on my disk. Every query was capped at 2022-12-30. No later price was read out, printed or used. That copy has since been deleted.
- SEC files were downloaded for 2010-2022 only.

## Consequences
- I should not design or tune the next CALM rule. Someone without this exposure should.
- For the 20 companies here, 2023-2026 returns have not been seen, but the companies were chosen by a model with general knowledge of those years. Treat a 2023-2026 test of them as weaker than a blind one. Data from 2027 on is the clean test.

## Cycles 7 to 9
- SEC volume, fails-to-deliver, filing and financial files were downloaded for 2022 and earlier only. The loaders stop if a later date appears.
- Federal contract totals were requested for contracts signed through June 2022.
- The SEC's current ticker list was used once, to recount the 4,586 events. It shows who is still listed in December 2026. It was not used in any cycle 7 to 9 score.
- No price, return, filing or signal from 2023 or later was opened. No one-shot test was run.

## Cycle 10
- Two YouTube videos the owner sent were read in full. They state results that run past 2022: S&P 500 +28.4% from January 2025 to September 2026, returns of a Trump-post strategy in the same months, crude oil and Plains All American over 11 years to 2026, and Cushing stocks in November 2025. Treat the oil-tank rule as already seen in 2023-2026.
- The EIA storage file holds later weeks. They were dropped in memory and never saved or shown.

## Cycles 11 and 12
- Takeover filings were downloaded through June 2022 and Treasury bill rates through 2022-12-30. Nothing later was opened.

## Cycles 15 to 17
- Claude had advised against designing a new CALM rule itself (see Consequences above). the owner asked for eggs again, so one formula was fixed for all products at once and applied to eggs unchanged. No CALM, egg or producer price after 2022-12 was opened.
- Producer prices, late-filing notices, failed deliveries and financial statements were used through 2022 only.

## Cycles 18 and 19
- Two university files contained months through 2025 and October 2026. Rows after 2022-12 were dropped in memory, never shown, and the downloads were deleted. data/ holds only the cut versions.
- Company values were checked against the SEC's per-company service, which also returns later filings. Only values from the filing being checked were kept.
- the owner's "keep going" was not taken as approval to open 2023-2026.
