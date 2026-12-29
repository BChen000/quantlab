# SPY trend timing · Prospective risk study

**Protocol SPY-RISK-01 · Version 1 · 26 December 2026**

**Recorded before any new results. Execution is blocked.** This Page fixes the research design. The QuantLab registry, data manifest, code hash and dated activation record are still outstanding. No study, monitoring job or paper order has started.

# Decision to make

Does a 12-month price rule reduce maximum drawdown by at least 5 percentage points relative to a passive allocation targeting the same volatility, while sacrificing at most 1.5 percentage points of net compound annual growth? Both conditions must hold.

The margins are working research choices. Five points requires a material reduction in losses. A 1.5-point annual concession already costs about 13% of terminal wealth over ten years at 6.5% versus 8% annual growth. The user has not stated a personal risk preference. Any change before activation needs a dated successor. After activation, any change requires a new future window.

# What has already been seen

| Evidence | Disposition |
| --- | --- |
| R-0017 and R-0007 | Development evidence only. The 1.4 response F-0020 reports 266 of 268 decisions identical. R-0017’s Sharpe difference against holding was +0.257, interval −0.238 to +0.752, p = 0.261. |
| R-0017 through March 2021 | The handoff records historical drawdowns of 22.3% for timing, 39.7% for a volatility-matched benchmark and 55.2% for holding. The timing rule lagged holding from 2010 through March 2021. These figures motivated the question. |
| April 2021 through registration | Quarantined for confirmation. The full dataset manifests, earlier proxy studies and access history are unavailable for inspection. A file ending in March 2021 cannot certify later dates. |
| Future data | Eligible only after all registration requirements pass. Historical warm-up never enters the score. |

Before activation, inventory all archived runs, development notebooks, reports, data versions, simulations and prior registrations. Record IDs, markets, dates, view/use category, source hashes and evidence only. Include SPY, S&P 500 indices and related ETFs, futures, panels and benchmarks. Do not extract performance fields. Unknown coverage stays excluded. Check later additions and local branches too.

# Lock and chronology

1. Use synthetic histories for implementation tests and previously seen data through March 2021 for engineering checks. Do not optimize. Verify exchange session dates, source schema, adjustment rules, available timestamps, no future data use and exact agreement across two implementations.

2. Before any new market-data evaluation, seal a dated, immutable manifest with the protocol text and hash, code and environment, named free data feeds with terms and vintage policy, calendar version, test family, seed and planned dates. Verify the live-updating feed supports SPY opens, closes, splits, ex-dates and payment dates. A frozen historical file alone is inadequate. If required fields cannot be obtained for free, stop.

3. Let M be the first NYSE month-end strictly after registration. At that close, use completed data only. Start both portfolios in cash at the next regular NYSE opening auction. Score 120 full opening-to-opening monthly intervals, ending at the first open after month-end M+120. Record all exchange dates in the manifest before activation. No early efficacy reads, extensions, replacement windows or search over horizons.

4. After locking, allow a blind process to compute warm-up inputs. Preserve at least 12 completed signal closes before the first of 60 matched historical return intervals. Record the decision before the next auction cutoff. A missing signal, late record, incomplete inputs or unexplained revision invalidates confirmation. Retain failures. Do not silently impute prices or restart after seeing results.

# Portfolio and clock

| Component | Locked rule |
| --- | --- |
| Instrument | SPY, USD, simulation, initial capital $100,000 each. Long only, unlevered, no outside deposits or withdrawals. |
| Signal | On the last regular session of each month, compare its official close to the arithmetic mean of the most recent 12 month-end closes including that close. Use split-only prices on a common basis known then. Strictly above means 100% SPY. A tie or lower means 100% cash. No 9–15 month sweep. |
| Execution | Submit an allocation after the signal, effective at the next valid regular open. Use a fractional, value-based opening allocation model with a self-financing cost adjustment. Never use the next open to select the target. This idealized proxy cannot establish auction capacity or broker support. At the final open liquidate all portfolios and charge costs. |
| Returns | Mark every session at the open. Include splits and dividends earned by eligible prior holders. Record receivables on the ex-date, credit cash once on payment, no borrowing against receivables. Apply percentages to investable assets, keep receivables in NAV, and hold cash distributions until the next rebalance. No dividend double counting. |
| Cash and costs | Zero interest on idle USD for every primary portfolio. Use 5 bp one way on actual absolute dollars traded including entry and final sale. This is a modeling assumption covering spread, fees and slippage. Solve target dollars = weight × (investable NAV − cost) with cost = 0.0005 × absolute trade dollars. No trading on unchanged holdings unless the scheduled target requires it. Pre-tax. |
| Secondary sensitivities | Recompute at 10 bp one way, and separately at 5 bp with a cash yield using the latest 3-month Treasury constant-maturity observation published at least two US business days earlier. Accrue simple daily interest on actual calendar days using ACT/365. Record availability and staleness. If unavailable, flag the sensitivity missing. Never promote a sensitivity to primary. |

# Primary comparator

Each month estimate how much SPY a passive portfolio would need to carry the timing rule’s recent volatility. Use 60 completed, paired monthly gross excess returns for a shadow timing rule and a fully invested SPY portfolio, under the same opening clock and zero cash yield. Only use intervals whose closing open is known by the current decision. Reconstruct shadow holdings without costs, including dividends. Apply the same history cutoff to both legs.

**SPY weight = min(1, standard deviation of timing returns / standard deviation of SPY returns).** Allocate the remainder to cash. If the denominator is zero, dates misalign or a required observation is missing, mark the study ungradable. Rebalance monthly under the same execution and cost rules. Never rescale the past with realized holdout volatility.

Report realized annualized daily volatility and the difference in exposure. If the ratio of realized timing volatility to comparator volatility is outside 0.85–1.15, or undefined, flag the match as inadequate and withhold a positive matched-risk conclusion. Do not change weights retrospectively. Show continuous SPY and monthly 70% SPY / 30% cash as secondary controls.

# Scoring and uncertainty

Use positive drawdown magnitudes. At every open, measure 1 − NAV / running maximum NAV, including starting wealth, opening costs and final liquidation. D is the largest such decline. Compute G = (final NAV / initial NAV)^(365.2425 / elapsed calendar days) − 1.

- Drawdown benefit B = D(comparator) − D(timing). Growth difference C = G(timing) − G(comparator). Report both in percentage points. A smaller loss is beneficial even where C is negative.

- Report the mean of the worst ceiling(5% × n) daily returns, longest time underwater with right-censoring, trade and switch counts, turnover, costs, exposure and performance relative to both secondary controls. Include dates of worst losses and all missed orders.

- Use 10,000 paired circular moving-block resamples of the two net portfolio paths. Index by complete months, draw 10 consecutive 12-month blocks with replacement using NumPy PCG64 seed 26122026, and concatenate daily returns in order within each block. Preserve initial entry and terminal liquidation costs exactly once by separating their wealth factors from internal returns. Include the first rebalance as entry only. Use the original ten-year annualization span. Rebuild both wealth paths and compute B and C on every draw. Use linear empirical quantiles.

- Report the 2.5th percentile for each lower bound as a conservative joint screen. Show 6- and 24-month blocks as sensitivity checks only. These intervals condition on the realized allocations. Drawdown is path dependent, there may be very few independent crashes and resampling cannot create unseen regimes. Avoid interpreting this as an exact probability of protection.

# Verdict fixed before activation

| Outcome | Rule |
| --- | --- |
| Ungradable | Integrity, timing, completeness or volatility comparability fails. Record why. |
| Miss | Valid comparison, but B < 5 points or C < −1.5 points. |
| Inconclusive | Both sample hurdles met, but either lower bound fails to clear its hurdle strictly. |
| Supports the risk objective | Both lower bounds clear their hurdles. Report disagreement across sensitivity checks. Independent review still required before any simulation decision. |

One prospective joint decision, one horizon, one rule. Record every alternative in the full QuantLab ledger, keep the historical 39-idea correction and dependencies visible, and disclose selection from earlier work. No secondary result may rescue the primary outcome. If additional confirmatory claims share this window, freeze their family and multiplicity control before access or keep them exploratory. No performance claim, scouting, scheduling, order submission or allocation is authorized by this document.

[Reference functions and synthetic tests](https://chatgpt.com/space/page_371c484a3ed88191840a33013dcd8445) · [QuantLab handoff](https://chatgpt.com/space/page_86e5a2b933e88191bb190f22f4d4ba7e)
