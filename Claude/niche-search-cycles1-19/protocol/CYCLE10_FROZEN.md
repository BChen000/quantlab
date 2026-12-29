# Cycle 10 frozen protocol, 2026-12-28, written before any return was computed
## Test 45: oil-tank owners and the weekly Cushing number
Source: a YouTube video the owner sent (LosingLoonies, "Using Satellite Photos to Trade Stocks"). It reports that buying five tank owners when Cushing crude stocks rise, and shorting them when stocks fall, beat 97% to 100% of coin-flip portfolios, 2015 to 2026. It assumes the number is known before the government publishes it. This test asks whether it works using the number after it is public.

- Data: EIA weekly Cushing crude stocks, week ending Friday. Only weeks through 2022 are kept; later rows are dropped in memory before anything is saved or shown.
- Public time: Wednesday 10:30 the next week, or Thursday if Monday, Tuesday or Wednesday is a federal holiday.
- Stocks: PAA, OKE, EPD, ET, ENB, equal weight, as one portfolio. They move together, so five separate passes are not five confirmations.
- Main rule: stocks up on the week = long, down = short, from the close of the publication day to the close of the next publication day.
- Cost: 0.05% of value per side each time a position changes.
- Period: 2011-06 to 2022-12.
- p: one-sided, 5,000 random reorderings of the same weekly signals, so the share of long weeks is the same.
- Counted as main test 45. Pass: Holm p < 0.05 over 45 tests, above zero after costs in 2011-2016 and 2017-2022, above zero without the best 1% of weeks.
- Shown only: the video's version (the week before publication, needs the number early); buying one day before publication; each stock alone; long-only against holding.
