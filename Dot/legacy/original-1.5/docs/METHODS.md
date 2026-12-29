# Methods, assumptions and limits

## Backtest

**Timing.** The signal uses the close of the last session of the month. The order fills at the next session's open. The last session is found from the exchange calendar, not from the next row of data, because the next row is in the future.

**Starting wealth** is the capital before the first trade, so the opening fee is part of the first return.

**Other timings.** An experiment can also fill at the next close, or at the same close that gives the signal (reference only). With `hold: overnight` the position is bought at the close and sold at the next open.

**Growth.** For a share held overnight and through the day:

- overnight: `split * (open + dividend) / previous close`
- session: `close / open`

Dividends are reinvested at the open on the ex-dividend date. The signal index reinvests at the close. The gap between the two is tiny.

**Trading.** With wealth `E`, holdings `a`, target weights `w` and cost rate `c`, wealth after trading solves `E' = E - c * sum(|w E' - a|)`. The fast engine iterates; the account engine uses bisection.

**Cash.** The one-month Treasury bill return for the month, spread evenly over its calendar days. That rate is known at the start of the month. Months without a published rate reuse the last one, and the report lists them.

**Costs.** Without a `liquidity` section: half spread plus slippage, as a percentage of each trade. With one, orders are limited by volume and pay market impact: see [EXECUTION.md](EXECUTION.md). The report repeats the test at other cost levels. A separate account check uses whole shares, dividends paid as cash, and orders capped at 1% of the previous day's volume.

## Metrics

| Metric | Formula |
|---|---|
| Return a year | `(end / start) ^ (365.25 / days) - 1` |
| Sharpe | mean excess return over T-bills / its standard deviation * sqrt(periods a year) |
| Sortino | mean excess return / sqrt(mean(min(excess, 0)^2)) * sqrt(periods a year) |
| Worst fall | smallest value of `wealth / highest wealth so far - 1` |
| Exposure | average weight in stocks at the close |
| Turnover | value traded / wealth / 2, per year |
| Alpha, beta | regression on buy and hold, Newey-West errors, lag `1.3 * sqrt(n)` |

## Tests

**Main test: Sharpe difference against buy and hold.** Ledoit and Wolf (2008), on monthly returns. The standard error uses the delta method and a quadratic spectral kernel. The p-values and interval come from a studentised circular block bootstrap with signed draws. Each test reports a symmetric two-sided p-value and the two one-sided ones. The experiment's alpha, 0.05 by default, sets the interval, the verdict and the power calculation. The verdict is "supported" only if the whole interval is above zero.

**Main test against a named rule.** An experiment can name its first comparison rule as the main one, if its idea is about that comparison. The choice is part of the registration. The method is the same. The table of comparison rules repeats the same test, not a second draw of it.

**Two Sharpe ratios.** The tables show the Sharpe ratio of daily returns. The main test uses monthly returns. Reports show both, side by side, for the strategy and for every rule it is compared with. The gap in the main test is the difference of the two monthly ones.

**Main test between two kinds of events.** For ideas that compare what happens after two events, such as a crossing and a failed approach. The estimate is the average move after the first kind minus the average after the second. Events cluster and their windows overlap, so whole blocks of days are drawn with replacement, events included. Each draw is divided by its own block-based standard error, and the interval is symmetric (a studentised circular block bootstrap). The block is at least twice the horizon. On made-up markets with clustered events and no difference, it gave a false alarm in 4% to 5.5% of cases at the 5% level for blocks of 30 to 180 days. The report repeats the test with other blocks and horizons, for each direction, and against zero. A regression with the move before the event and the volatility allows for events that are not alike.

**Block length.** Politis and White (2004) with the 2009 correction, applied to returns and squared returns of the strategy, the benchmark and their difference. The longest wins, with a floor of 6 months. The report repeats the test with other lengths.

**Intervals.** Stationary bootstrap (Politis and Romano 1994). Strategy, benchmark and cash months are drawn together.

**Timing tests.** Both tests below replay the executed strategy month by month: the same fills, signal, start date, costs and scoring months as the main test. The run stops if their observed Sharpe difference does not equal the main one. They are left out when a strategy cannot be replayed exactly. They ask different questions from the main test and never replace it.

**Signal shift.** The signal is moved along the calendar by every possible number of months. The p-value is the share of shifts that do at least as well.

Rules that decide every day use the same idea on daily returns: the whole sequence of days held and not held is rotated by every possible number of days, with trading costs recalculated. The unrotated sequence must reproduce the strategy's Sharpe ratio exactly, or the run stops. On 200 to 400 made-up markets without any pattern, it raised a false alarm at the 5% level 1% to 7% of the time, depending on the rule.

**Against simpler rules.** A report can compare the strategy with named simpler rules, using the main test's method. If two rules differ in so few months that some bootstrap samples contain no difference at all, no range or p-value is given. These comparisons support the reading of a result. They never set the verdict.

**The same clock times on other days.** For opening-range rules with one confirmed entry and no filter. All entry times are moved together to other sessions, 199 times. Each time the rule trades again in full, with that day's own range, stop and target, the same volume limit and all costs. The p-value is `(1 + number at least as good) / (1 + 199)`, on the average net result of a trade.

**Clock times, diagnostic only.** The price change between the first and last minute of each trade, compared with the same clock times on other days. It leaves out costs and sizes, and the exit time comes from what happened after the entry. Version 1.4 called this a control. It is not one.

**Placebo levels.** For the density rule. Every day's price levels are moved by the same number of steps of the 200-step grid, wrapping round. The p-value is `(1 + number at least as good) / (1 + 199)`.

**Signal shift with the order engine.** 199 evenly spaced shifts instead of all of them, each with its own fills.

**No-trend simulations.** Each month's surprise gets a random sign, which keeps the volatility path and removes trends. The part before the trade and the part after it flip together. The rule then runs on the fake history. Without trends, a timing rule should have a *lower* Sharpe ratio than buy and hold, because it earns the stock premium only part of the time. So a rule can pass this test and still not beat buy and hold.

**Best of many lengths.** Hansen (2005) consistent test, using studentised Sharpe differences.

**Deflated Sharpe.** Bailey and López de Prado (2014), on the return above a fixed mix with the same average exposure. It counts the primary rule, every other rule in the run and the walk-forward. The same rule written two ways counts once.

**Many ideas.** Each idea gets one p-value: the larger of the main test's two-sided p-value and twice its "greater" one-sided p-value, or 1 if the strategy did worse than buy and hold. If the main test is against another rule, that comparison is used. If an idea has several executable experiments, the smallest is multiplied by their number. Runs that were withdrawn later still count in that number. Benjamini-Hochberg, Benjamini-Yekutieli and Holm then correct over every idea Dot has collected, with p = 1 for untested ones. An idea survives if its Benjamini-Yekutieli value is at most 0.05, which holds under any dependence. Confirmatory and exploratory experiments are corrected separately. Reference experiments are left out. The screen only looks for rules that do better. A tiny p-value of a losing rule says that it did worse, and is shown but not corrected.

**Walk-forward.** The length is chosen again every 12 months by training Sharpe ratio, using only earlier returns.

**Power.** The smallest detectable difference is `(1.96 + 0.84) * standard error`, for 80% power at the 5% level.

## Rules added in version 1.5

**Crossings and failed approaches.** Levels are the density peaks of the breakout rule, built from the days before. A crossing is a close on the other side of a level than the close before. A failed approach is a day whose high or low passes a level while the close stays on the old side. Days that fail both ways are left out.

**Hurst exponent.** Rescaled range of daily log returns on blocks of 8, 16, 32 and so on, up to half the window. The slope of the log average range on the log block size, minus the slope expected for pure chance (Anis and Lloyd 1976), plus 0.5. On random numbers it averages 0.4955. On made-up series with a true value of 0.3, 0.4, 0.6, 0.7 and 0.8 it gives 0.35, 0.42, 0.57, 0.63 and 0.69, so it pulls toward the middle.

**Autocorrelation filter.** The first autocorrelation of the same returns, plus one divided by their number, which removes most of its bias.

**Residual momentum.** The last 60 monthly returns of each industry are standardised. The first principal components of their correlation matrix are removed. The score is the sum of what is left over months 12 to 2 before the decision, divided by its standard deviation. Everything uses past months only.

## False-alarm rates

`tools/calibrate.py` runs each test on 1,000 fake histories with heavy tails and volatility clustering, where nothing real is there to find. The target is 5%.

| Test | 267 months | 1,191 months |
|---|---:|---:|
| Sharpe difference, two-sided (main) | 5.9% | 5.7% |
| Sharpe difference, greater | 5.9% | 6.9% |
| Sharpe difference, less | 6.3% | 4.7% |
| Best of 8 variants | 5.0% | 6.5% |
| Signal shift | 0.9% | 6.3% |
| No trends, random signs | 2.6% | 3.7% |
| No trends, shuffled | 5.1% | **9.9%** |

The chance that the main test finds a true Sharpe difference of 0.2 between two series with a correlation of 0.8 is 29% with 267 months and 88% with 1,191.

## Limits

- **The past is not fresh.** See the evidence grades in [CRITIQUE.md](CRITIQUE.md).
- **One country.** The US was one of the best markets of the last century.
- **Matched benchmarks use hindsight.**
- **Flat costs** ignore that trading was far more expensive before about 1975.
- **Dividends** count on the ex-date, about six weeks before SPY pays them.
- **No taxes.**
- **The block bootstrap** cannot create a kind of crash that is not in the data.
- **Refilled accounts.** With `capital_mode: constant` the account starts every day, or every session, with the same money. Its yearly return chains the daily returns. It is not what one untouched account would have earned.
- **Leaving out trades** shows how concentrated a result is. All other fills stay as they were, though an account of another size would have traded differently.
- **Opening prices** come from the data vendor. An order at the open may fill elsewhere.
- **Multiplicity** only counts ideas sent to QuantLab. Ideas Dot threw away are invisible unless it reports them, which is why its format has the `total_collected` and `variants_seen` fields.

## References

- Donier, Bonart (2015), A Million Metaorder Analysis of Market Impact on the Bitcoin, arXiv 1412.4503
- Anis, Lloyd (1976), The expected value of the adjusted rescaled Hurst range of independent normal summands, Biometrika
- Blitz, Huij, Martens (2011), Residual Momentum, Journal of Empirical Finance
- Bailey, López de Prado (2014), The Deflated Sharpe Ratio, Journal of Portfolio Management
- Benjamini, Yekutieli (2001), Annals of Statistics
- Faber (2007), A Quantitative Approach to Tactical Asset Allocation, Journal of Wealth Management
- Hansen (2005), A Test for Superior Predictive Ability, Journal of Business and Economic Statistics
- Ledoit, Wolf (2008), Robust Performance Hypothesis Testing with the Sharpe Ratio, Journal of Empirical Finance
- McLean, Pontiff (2016), Does Academic Research Destroy Stock Return Predictability?, Journal of Finance
- Politis, Romano (1994), The Stationary Bootstrap, JASA
- Politis, White (2004) and Patton, Politis, White (2009), Econometric Reviews
