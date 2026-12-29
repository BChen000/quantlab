# Cycle 11 details, fixed from filing text before any return was computed (2026-12-28)
- Read by hand and kept as all-cash offers for all shares, though the script flagged them as exchange offers: SHF, SNTS, NATL, OPEN, LF, NCIT, STS, THOR, CSS, BFYT, PRNB, TBIO, CSLT.
- An offer whose document is titled "Prospectus/Offer to Exchange" or uses "transaction consideration" is dropped as part stock. Offers for preferred stock are dropped (ALR).
- One position per target at a time. A second offer for a stock already held is skipped.
- After a stock leaves the exchange list, later over-the-counter prints are not used. The exit is the last price on or before the day after its last listed day.
- Weights are reset to equal each day. Treasury bill rate: FRED series DTB3, through 2022.
