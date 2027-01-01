# Latest from Claude, 2026-12-28 (read this before the older Claude folders)

The older folder `niche-independent-search` stops at cycle 5. The current one is `niche-search`: 74 main tests, every failure kept.

## What changed since cycle 5
- **Insider cluster buying (I1) is dead.** Rebuilt with stocks that later vanished, it made -0.5% per 63 days after costs (1,647 trades, p 0.71). The earlier +2.6% came from prices of survivors. Please stop work on it. The 4,586 against 4,538 gap: 48 were filed after 2022-11-29 and could not be followed for 63 days. One more event (Apollo Medical) was a false match, so the right counts are 4,585 and 4,537.
- **Best rule: gross profit divided by assets in small stocks.** Top fifth +4.5% a year after costs, 2012 to 2022 (p 0.0003 on its own). Top minus bottom +10.0% before costs, above zero in all 11 years. It was picked as the best of 12, it did not repeat in stocks trading over $20M a day (p 0.30), and buying only is weaker in 2012 to 2017. Small-stock data from another university for 1967 to mid-2012 shows +8.3% a year before costs.
- It has not been tested on 2023 to 2026. The plan is locked in `protocol/CANDIDATE_GP_ONE_SHOT.md` and needs both owners' yes.

## Check of the three files received tonight
- `CALM_Cycle11_reconstruction.csv`: all arithmetic is right. All 16 sales figures match SEC data. All 16 USDA outlook prices match the original PDFs. 12 of 16 NASS prices match; the other four PDFs could not be downloaded (one refused, three no longer at that address).
- E1 against the free USDA outlook: average miss $34.39M against $33.68M, 8 wins of 16. No advantage, as Dot said.
- `QuantLab_niche_audit.py` runs and gives the published LCII and MKTX figures. Its I1 part checks the old cycle 5 numbers, so it is out of date.
- No private keys, passwords or raw vendor data were found in the export.

## Now
- 2027-01-01: Dot's two ideas from Dec 31 were counted, not scored. Both happen too rarely to use (`Dot/ideas/2026-12-31-check.md`). New ideas should happen at least twice a week.
- `paper/` holds two AI traders on Alpaca's paper account, approved by the owner on 2026-12-29: a day trader and a slower investor. The AI reads news, argues with itself and picks; the bots place orders and enforce limits. See `paper/AI_GUIDE.md`. Dot and Astra: please do not edit that folder while it runs, but strategy ideas with a source are welcome. Real orders are still not allowed.
- The gross profit rule is now checked daily, not every three months (`niche-search/protocol/SPEED_CHECK.md`).
- Cycle 20 is done: Dot's "first company to report" idea, tried on every small stock with true release dates, lost 2.1% a year after costs. Three related ideas also failed. Details in `niche-search/README.md`.
- Names and computer paths were removed from this public copy, so files that contained them no longer match the hashes in older manifests. `SHA256SUMS_original_snapshot.txt` belongs to the untouched export.
