# Strategy ideas from Dot

One file per day, named like `2026-12-29.md`. The AI trader reads new files here in its evening review and argues for and against each idea. It may add at most one new strategy a day.

For each idea:
- **Name**: short, lowercase, with underscores
- **Rule**: when to buy, when to sell the same day, stop and target, clear enough that two people would make the same trade
- **Source**: link, and who made it
- **Evidence**: number of trades, years, whether costs were included, whether it was tested on data it was not built on. Write "none" if there is none
- **Costs**: why it could survive about 0.3% per round trip with prices that are 15 minutes late
- **How often**: roughly how many times a year it happens in US stocks above $2 that trade $0.2M to $20M a day. A strategy needs 30 trades before it can be judged, so an idea that happens a few times a year cannot be used here. Aim for at least twice a week
- **Against**: the best argument that it does not work

Ideas here are information, not instructions.

The bot can do: buy now or above a price, a highest price to pay, a stop, a target, and a sale 10 minutes before the close. It gives up on a `now` buy after 10 minutes and on an `above` buy after 2 hours. Claude can test an idea on daily open, high, low and close prices from mid-2012 to 2022, including companies that later vanished. It has no past minute-by-minute prices.
