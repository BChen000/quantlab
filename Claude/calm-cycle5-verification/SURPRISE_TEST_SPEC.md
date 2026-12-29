# CALM surprise test - written before scoring (2026-12-27 ET)
Disclosure: while searching for estimates I had already seen several of the consensus numbers and the actual results.
This spec is therefore fixed before scoring, but it is NOT blind and is not a preregistration.

Frozen rule, unchanged: E1 revenue = prior-year same-quarter revenue + prior-year dozens sold x (1 - prior-year specialty share)
x (USDA market egg price latest month - same month a year earlier). No fitting, no new parameters, nothing after 2022-12-28.

## Official test P1
A row counts only if ALL hold: (a) revenue estimate for the same fiscal quarter; (b) published before the USDA release time
(3:00 pm ET on the signal date); (c) publication date shown on the page; (d) site terms allow keeping it in this project.
Fewer than 8 rows = UNGRADED. No substitution of later estimates.

## Diagnostic D1 (timing passes, not admitted because of terms and because it is EPS)
Zacks EPS estimates dated before the signal. The frozen model has no EPS output, so a bridge is needed:
prior-year diluted EPS + (E1 gross profit - prior-year gross profit) x (1 - 0.21) / prior-year diluted shares.
The bridge is new, not part of the frozen rule. Report direction only.

## Diagnostic D2 (late estimates; fails (b), so it cannot support a trade at the signal date)
Revenue consensus published around the earnings release. One value per quarter, by fixed priority:
1 dated preview before the release; 2 dated release-day article; 3 later table. Alternates used only as a sensitivity.
model gap = E1 - consensus. surprise = actual - consensus.
- direction hits, exact one-sided binomial at 50%, and against always guessing the more common direction
- Pearson and Spearman, permutation p (100,000 draws, seed 1)
- slope of surprise on model gap through the origin
- average miss of E1, consensus, B0, B1, B3 on the same rows
- same direction test for B0 and B1 in place of E1
- E1 year-over-year direction hits, to compare with surprise direction hits
- splits: 2019-20, 2021-22, drop 2022, drop the two quarters after the sales definition change, leave one out
Pass needs: direction p < .05 AND correlation p < .05 on all rows, and same sign in both halves. Otherwise FAIL.
Gross profit surprises: no dated gross profit consensus found = UNGRADED.
