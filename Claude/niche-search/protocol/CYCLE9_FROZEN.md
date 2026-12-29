# Cycle 9 frozen protocol, 2026-12-28, written before any outcome was computed
## Test 44: small-holder priority in company buyback offers
Where the idea came from: test 41 (company buyback offers, 89 trades, +5.2% after costs, too few to judge) was already known, so this is not a fully fresh look at these events. It uses a different trade: collecting the company's payment, not holding for 63 days.
Why it could exist: in most of these offers the company must buy all shares from anyone who owns fewer than 100 and tenders all of them, before it cuts back larger holders. The gain is limited to 99 shares per account, so large firms have no reason to compete it away.

- Events: SC TO-I filings 2012-05 to 2022-09 by listed companies offering cash for common stock, whose text gives priority to odd lots.
- Buy 99 shares at the close of the first trading day after filing if that close is below the highest price on offer (the fixed price, or the top of the range). Agree to whatever price the offer sets.
- Receive the final price stated in the company's last amendment. If the offer was withdrawn, or the final price cannot be found, sell at the market close on the first trading day after the deadline. Both cases are counted and shown.
- Cost: half the modelled spread, because the tender itself is not a market trade. Broker fees for tendering vary and are shown separately at $0 and $39 per offer.
- Terms and final prices that the script reads as impossible are read by hand from the filing before any return is computed.
- Compared with 20 matched stocks (dollar volume, trailing 126-day return) over the same days. One-sided placebo p from 2,000 draws, averaged by month as before.
- Pass: Holm p < 0.05 over 44 main tests, above zero after costs in 2012-2017 and 2018-2022, and above zero without the best 1% (at least the best 2) of trades.
- Shown, not used to pass: offers where the entry price was below the lowest price on offer; dollars earned per year on 99 shares; worst losses.
