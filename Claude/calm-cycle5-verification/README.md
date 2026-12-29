# CALM Cycle 5 verification (2026-12-27 ET)
Verdict: forecasts reproduce exactly. The official analyst-surprise test is UNGRADED (0 of 16 usable rows). The late-estimate diagnostic FAILS.
Frozen rule unchanged. No 2023-2026 file, price or result was used. QuantLab was opened read-only and nothing was changed.

## Reproduction
- 208 input values re-read from 16 original USDA text releases and 20 original Cal-Maine 8-K exhibits: 0 mismatches.
- 180 core forecasts, 32 wholesale and 11 specialty forecasts: 0 differences (rounding only).
- All 51 files match the Cycle 5 manifest. All 16 wholesale PDFs match the live USDA copies.
- Average revenue miss, 14 common quarters ($M): E1 34.92, last quarter 69.70, prior year 124.36, trend 108.28.

## Estimates found
- Published before the signal: 3 of 16 quarters (2022-05, 2022-08, 2022-11). All EPS, none revenue, all during the 2022 bird flu outbreak.
- Terms clearly allow keeping them in this project: 0 of 3.
- Published around the earnings report (too late for the signal): 16 of 16 quarters, revenue. Sources in estimate_sources.csv. Values were not kept.

## Late-estimate diagnostic (all 16 quarters)
| Check | Result |
|---|---|
| Direction of surprise | 10 of 16, p = 0.23 |
| 2019-20 / 2021-22 | 6 of 8 / 4 of 8 |
| Pearson correlation | 0.40, p = 0.062 |
| Spearman correlation | 0.43, p = 0.048 |
| Pearson without 2022 | 0.02 |
| Average miss: E1 / analysts | $34.4M / $14.3M |
| E1 closer than analysts | 4 of 16 |
| Year-over-year direction: E1 / analysts | 15 of 16 / 16 of 16 |
| Same test using last quarter / prior year | 8 of 15 / 6 of 16 |
| Alternate estimate values | 10 of 16, Pearson 0.34, p = 0.10 |

D1, the 3 early EPS rows: model above estimate 3 of 3, actual above estimate 3 of 3. One outbreak, one direction, and the EPS bridge is new. Not evidence.

## Every failure and gap
1. Official test cannot be graded: no early revenue estimates, and no source with clear reuse rights.
2. 13 of 16 signals have no early estimate of any kind.
3. Late-estimate test fails its own pass rule (direction p, Pearson p).
4. Second half is a coin flip (4 of 8). Without 2022 the correlation is zero.
5. Three of the 10 hits had a model gap under $1M (2020-08, 2021-05, 2022-11), so they are close to ties.
6. Analysts were more accurate in 12 of 16 quarters. Their numbers were published later, so this is not a like-for-like race.
7. Six late values come from tables published after the event, two of them undated. One was backed out of a quoted growth rate. One is rounded to the nearest $1M.
8. Sales definition changed in fiscal 2023: year-ago sales were restated from 331.704 to 324.986 and from 390.903 to 381.723. The last two rows mix definitions, and the same change can flip a small surprise.
9. Gross profit forecast loses to simply repeating last quarter (52.61 vs 49.00). No gross profit estimates exist, so that surprise test is ungraded.
10. Revenue forecast beats last quarter in only 4 of 8 quarters in 2021-22. Cycle 5's own corrected p-value is 0.115.
11. Wholesale 2022-05-31 file is stamped June 1, 2022, one day after the signal. W1 was already rejected.
12. The test spec was not blind: estimates and results were visible in search results first.
13. Five estimate pages were opened with an automated browser before the terms were read. Zacks and Yahoo bar automated collection and Nasdaq bars capturing content. Collection stopped and no values were saved. One guessed Zacks address was also opened and not read.
14. Holdout exposure: search results showed 2023-2026 Cal-Maine earnings figures and a few share price reactions. None used. The same workspace also holds price files through December 2026 from an unrelated stopped test, and a few CALM price rows were printed then.
15. Two early searches returned no result and were replaced by later ones.

## To run
Put calm_inputs.csv, harder_benchmarks.json, wholesale_*.{csv,json} and specialty_*.{csv,json} from the Cycle 5 folder beside the scripts, then run reproduce.py and variants.py.
The analyst-surprise scoring script is not included because it contains third-party estimate values.
